// VoxbotzSend.cpp - Voxbotz Send: feeds the track it is inserted on into the Voxbotz robot.
//
// SPDX-License-Identifier: MIT
//
// The MPC gives an instrument plugin no audio input, so Voxbotz cannot hear another track by itself. Insert this effect
// on that track (a vocal sample, a drum loop, a synth, or an audio track with the microphone and monitoring on):
//
//   Level    : what is sent (-24 .. +24 dB)
//   Low Cut  : takes rumble and boom out of what is sent, 20 .. 600 Hz (the track itself is not touched)
//   Squeeze  : a compressor on what is sent, so quiet words still open the bands
//   Send To  : Voice = this track speaks and Voxbotz sings with it; Synth = this track is what the robot's words open
//   Thru     : On = this track still sounds as usual; Off = it is silent and only Voxbotz is heard
//   Send     : Off = nothing is sent (the plugin just passes audio)
//
// Two of them can run at once: one track as the voice, another as the synth. With two on the same side the last one
// processed wins. The path is a small shared-memory ring (src/vb_bus.h): no allocation, locks or files in process().

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "../../src/vb_bus.h"

#include <atomic>
#include <cmath>
#include <cstdio>

using namespace vb;

namespace {
enum P { kLevel = 0, kLowCut, kSqueeze, kTo, kThru, kSend, kNumParams };
constexpr int kChunk = 512;
inline float clean(float x, float lo, float hi) { return !(x >= lo) ? lo : x > hi ? hi : x; }
}

class VoxbotzSend : public mpc::Plugin
{
public:
    VoxbotzSend() : mpc::Plugin(makeInfo())
    {
        addParam(mpc::floatParam("level", "Level", -24.0f, 24.0f, 0.0f, "", 1));          // parameter 0: harmless when nudged
        addParam(mpc::logParam("lowcut", "Low Cut", 20.0f, 600.0f, 80.0f, ""));
        addParam(mpc::floatParam("squeeze", "Squeeze", 0.0f, 100.0f, 30.0f, ""));
        addParam(mpc::choiceParam("to", "Send To", {"Voice", "Synth"}, 0));
        addParam(mpc::choiceParam("thru", "Thru", {"Off", "On"}, 0));
        addParam(mpc::choiceParam("send", "Send", {"Off", "On"}, 1));
        writer_.id = bus_.newId();
        addProgram("This Track Speaks", {0.0f, 80.0f, 30.0f, 0.0f, 0.0f, 1.0f});
        addProgram("Microphone", {6.0f, 120.0f, 60.0f, 0.0f, 0.0f, 1.0f});
        addProgram("Drums Speak", {0.0f, 20.0f, 0.0f, 0.0f, 1.0f, 1.0f});
        addProgram("Track Is The Synth", {0.0f, 20.0f, 10.0f, 1.0f, 0.0f, 1.0f});
        addProgram("Synth And Dry", {0.0f, 20.0f, 10.0f, 1.0f, 1.0f, 1.0f});
    }

    bool formatValue(int i, float v, std::string& out) override
    {
        char b[24];
        if (i == kLevel) std::snprintf(b, sizeof(b), "%.1f dB", v);
        else if (i == kLowCut) { if (v < 20.5f) std::snprintf(b, sizeof(b), "Off"); else std::snprintf(b, sizeof(b), "%.0f Hz", v); }
        else if (i == kSqueeze) std::snprintf(b, sizeof(b), "%.0f %%", v);
        else return false;
        out = b;
        return true;
    }

    void prepare(double, int) override { reset(); }
    void reset() override { wipe_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const int total = ctx.numFrames;
        if (total <= 0 || ctx.numOutputs < 1) return;
        const float fs = ctx.sampleRate > 8000 ? (float)ctx.sampleRate : 44100.0f;
        const float gT = std::pow(10.0f, get(kLevel) / 20.0f), tT = get(kThru) > 0.5f ? 1.0f : 0.0f;
        const float sq = clean(get(kSqueeze), 0.0f, 100.0f) * 0.01f, cut = clean(get(kLowCut), 20.0f, 600.0f);
        const bool send = get(kSend) > 0.5f;
        const int lane = get(kTo) > 0.5f ? 1 : 0;
        if (wipe_.exchange(false, std::memory_order_acq_rel)) { gain_ = gT; thru_ = tT; env_ = 0; for (auto& c : hp_) c[0] = c[1] = 0; }
        const float* inL = (ctx.inputs && ctx.numInputs > 0) ? ctx.inputs[0] : nullptr;
        const float* inR = (ctx.inputs && ctx.numInputs > 1 && ctx.inputs[1]) ? ctx.inputs[1] : inL;
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : nullptr;
        const float k = 1.0f - std::exp(-1.0f / (0.02f * fs));
        const float up = 1.0f - std::exp(-1.0f / (0.003f * fs)), dn = 1.0f - std::exp(-1.0f / (0.12f * fs));
        // two-pole high-pass (state variable), only on what is sent
        const float g = std::tan(3.14159265f * cut / fs), a1 = 1.0f / (1.0f + g * (g + 1.4142f)), a2 = g * a1, a3 = g * a2;
        const bool filter = cut > 20.5f;
        const float make = 1.0f + 2.2f * sq;
        for (int done = 0; done < total;)
        {
            const int n = total - done < kChunk ? total - done : kChunk;
            float sl[kChunk], sr[kChunk];
            for (int i = 0; i < n; ++i)
            {
                // processing is in place: read the inputs of a frame before writing its outputs
                const float l = inL ? inL[done + i] : 0.0f;
                const float r = inR ? inR[done + i] : l;
                gain_ += k * (gT - gain_);
                thru_ += k * (tT - thru_);
                float x[2] = {std::isfinite(l) ? l : 0.0f, std::isfinite(r) ? r : 0.0f};
                for (int c = 0; c < 2 && filter; ++c)
                {
                    const float v3 = x[c] - hp_[c][1], v1 = a1 * hp_[c][0] + a2 * v3, v2 = hp_[c][1] + a2 * hp_[c][0] + a3 * v3;
                    hp_[c][0] = 2 * v1 - hp_[c][0] + 1e-20f; hp_[c][1] = 2 * v2 - hp_[c][1];
                    x[c] = x[c] - 1.4142f * v1 - v2;
                }
                const float p = std::fmax(std::fabs(x[0]), std::fabs(x[1])) * gain_;
                env_ += (p > env_ ? up : dn) * (p - env_);
                const float squeeze = make / (1.0f + sq * 7.0f * env_);
                sl[i] = x[0] * gain_ * squeeze;
                sr[i] = x[1] * gain_ * squeeze;
                outL[done + i] = l * thru_;
                if (outR) outR[done + i] = r * thru_;
            }
            if (send) writer_.write(bus_.lane(lane), sl, sr, n);
            done += n;
        }
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Voxbotz Send";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('V', 'x', 'S', 'd');
        i.version = 1000;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.tailSamples = 1;
        return i;
    }

    Bus bus_;
    BusWriter writer_;
    std::atomic<bool> wipe_{true};
    float gain_ = 1.0f, thru_ = 1.0f, env_ = 0.0f, hp_[2][2]{};
};

GC_PLUGIN_ENTRY(VoxbotzSend)
