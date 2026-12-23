// GreasyCratez Voxbotz: a talking robot. A 24-band vocoder synth that needs no microphone.
//
// Signal flow (the engine is src/vb_engine.h, which explains each part; the robot's own voice is src/vb_speech.h):
//   WHO SPEAKS: the robot's words / a live track (from the insert Voxbotz Send) / a take of it / a drum pattern
//     -> freeze, stutter, patch, rise and fall -> how far each of 24 bands is open --+
//   WHAT SINGS: the keys (and chord keys) and / or another track ---------------------+-> VOCODER + CHOIR + COMPUTER
//                                                                  \-------------------> TALK BOX
//     -> frequency shifter -> ensemble -> phaser -> drive -> low / high -> echo -> reverb -> volume -> out
//   The two tracks arrive over src/vb_bus.h: the MPC gives an instrument no audio input.
//
// Parameters (the list, order and ids live in tools/panel.py, which writes src/vb_params.h; never reorder them):
//   0 Volume (the MPC nudges parameter 0 on every load, so it is the harmless one), then the pages VOX, SPEAK, EARS,
//   ROBOTS, FILTER, BANDS, SYNTH, PLAY, SPACE and BENT. The last 19 are display parameters (sixteen mouth columns, the
//   eyes, the bulb, which word is spoken). They are worked out on the audio thread and reported about twelve times a second, at
//   most eight in a block, only when a picture would change, never in the two seconds after a load.
// State: the parameters, and after them the recorded takes (frames, not sound: 2.7 KB a second).
#include "vb_engine.h"
#include "vb_bus.h"
#include "vb_bank.h"
#include "gc_preset_report.h"

using namespace vb;

class Voxbotz : public mpc::Plugin {
  public:
    Engine eng;
  private:
    Fx fx;
    Bus bus;
    BusReader voiceIn, synthIn;
    static constexpr int kMaxBlock = 4096;
    std::vector<float> micL, micR, trL, trR;
    std::atomic<bool> clear{true};
    float sr = 44100, volume = 0;
    static constexpr int kShow = Count - kSound;
    int shown[kShow], liveClock = 0, liveQuiet = 0, liveNext = 0;
    float lamp[kShow]{};
    std::vector<Take> staged;                       // takes from a loaded project, handed over in process()
    std::atomic<int> stagedReady{0};

    static mpc::PluginInfo infoForHost() {
        mpc::PluginInfo i;
        i.name = "Voxbotz";
        i.vendor = "GreasyCratez";
        i.isInstrument = true;
        i.uniqueId = MPC_FOURCC('V', 'x', 'b', 'z');
        i.version = 1000;                               // 0.1.0 = X*10000 + Y*1000 + Z*10
        i.numInputs = 0;
        i.numOutputs = 2;
        i.tailSamples = 441000;
        return i;
    }
    void bank() {
        std::array<float, Count> seed{};
        for (int j = 0; j < Count; j++) {
            auto d = descriptor(j);
            if (j >= kSound) d.automatable = false;
            addParam(d);
            seed[size_t(j)] = d.def;
        }
        for (const auto& program : factoryBank) {
            auto p = seed;
            for (int j = 0; j < program.count; j++) p[size_t(program.values[j].id)] = program.values[j].value;
            addProgram(program.name, std::vector<float>(p.begin(), p.end()));
        }
    }
    static int pick(float x, int n) { return std::min(n - 1, std::max(0, int(x + 0.5f))); }
    static int whole(float x) { return int(std::floor(x + 0.5f)); }
    static float level(float x) { x *= 0.01f; return x * x; }
    static float db(float x) { return std::pow(10.0f, x / 20.0f); }

    // ---- parameters -> engine settings, once a block ------------------------------------------------------
    void derive(const float* p, const mpc::ProcessContext& ctx) {
        Ctl& c = eng.c;
        c.sr = sr;
        c.bpm = float(ctx.transport.bpm);
        if (!ctx.transport.tempoValid || !(c.bpm >= 20 && c.bpm <= 400)) c.bpm = 120;
        c.source = pick(p[ksource], 5); c.speed = p[kspeed] * 0.01f; c.shift = std::exp2(p[kshift] / 12); c.hiss = p[khiss] * 0.01f;
        c.vocode = level(p[kvocode]); c.choir = level(p[kchoir]); c.talkbox = level(p[ktalkbox]); c.compute = level(p[kcompute]);
        for (int i = 0; i < 8; i++) c.word[i] = pick(p[kw1 + i], NWORDS);
        c.trig = pick(p[ktrig], 4); c.slur = p[kslur] * 0.01f; c.inflect = p[kinflect] * 0.01f; c.diction = p[kdiction] * 0.01f;
        c.rec = pick(p[krec], 2) == 1; c.take = pick(p[ktake], 4); c.tStart = p[ktstart] * 0.01f; c.tLen = p[ktlen] * 0.01f;
        c.gain = db(p[kgain]); c.gate = p[kgate] * 0.01f; c.even = p[keven] * 0.01f; c.clarity = p[kclarity] * 0.01f;
        c.follow = p[kfollow] * 0.01f; c.snap = pick(p[ksnap], 5); c.skey = pick(p[kskey], 12); c.accent = p[kaccent] * 0.01f;
        c.freeze = pick(p[kfreeze], 2) == 1; c.stutter = pick(p[kstutter], 8); c.rise = p[krise]; c.fall = p[kfall];
        c.csrc = pick(p[kcsrc], 3); c.cgain = db(p[kcgain]); c.cthru = 0.6f * level(p[kcthru]); c.vthru = level(p[kvthru]);
        c.vowel = p[kvowel] * 0.01f; c.csize = std::exp2(p[kcsize] * 0.0045f); c.catk = p[kcatk]; c.crel = p[kcrel];
        c.tbite = p[ktbite] * 0.01f; c.tdrive = p[ktdrive] * 0.01f; c.tmouth = p[ktmouth] * 0.01f; c.tube = p[ktubes] * 0.01f;
        c.crate = p[kcrate]; c.cbits = std::max(1, std::min(8, whole(p[kcbits]))); c.ccrush = p[kccrush] * 0.01f; c.cbuzz = p[kcbuzz] * 0.01f;
        c.beat = pick(p[kbeat], 8); c.bgate = p[kbgate] * 0.01f; c.bdecay = p[kbdecay] * 0.001f; c.bswing = p[kbswing] * 0.01f;
        c.bands = pick(p[kbands], 4); c.width = p[kwidth] * 0.01f; c.tilt = p[ktilt] * 0.01f; c.spread = p[kspread] * 0.01f;
        c.patch = pick(p[kpatch], 6); c.pamt = p[kpamt] * 0.01f; c.stretch = p[kstretch] * 0.01f; c.reso = p[kreso] * 0.01f;
        c.mdepth = p[kmdepth] * 0.01f; c.mrate = p[kmrate]; c.msync = pick(p[kmsync], 8); c.mshape = pick(p[kmshape], 6);
        c.fmix = p[kfmix] * 0.01f; c.fhz = p[kfhz]; c.ffb = p[kffb] * 0.01f; c.fwide = p[kfwide] * 0.01f;
        for (int i = 0; i < 16; i++) c.lev[i] = p[kl1 + i] <= -35.9f ? 0.0f : db(p[kl1 + i]);
        c.w1 = pick(p[ko1wave], 5); c.o1 = float(whole(p[ko1oct])); c.s1 = p[ko1shape] * 0.01f; c.l1 = level(p[ko1lev]);
        c.w2 = pick(p[ko2wave], 5); c.o2 = whole(p[ko2semi]) / 12.0f + p[ko2det] / 1200.0f; c.l2 = level(p[ko2lev]);
        c.sub = level(p[ksub]); c.noise = level(p[knoise]); c.ring = level(p[kring]); c.fat = p[kfat] * 0.01f;
        c.atk = p[katk]; c.rel = p[krel]; c.glide = p[kglide]; c.kmode = pick(p[kkmode], 3);
        c.chord = pick(p[kchord], 15); c.chordKey = pick(p[kckey], 24); c.voicing = pick(p[kvoicing], 4); c.strum = p[kstrum] * 0.001f * sr;
        c.vib = p[kvib] * 0.01f; c.vrate = p[kvrate]; c.vdelay = p[kvdelay] * 0.001f; c.wheel = pick(p[kwheel], 4);
        c.octave = float(whole(p[koctave])); c.tune = p[ktune] * 0.01f; c.bendRange = p[kbend]; c.vel = p[kvel] * 0.01f;
        c.ens.sr = sr; c.ens.ens = pick(p[kens], 5); c.ens.eDepth = p[kensdepth] * 0.01f; c.ens.eRate = p[kensrate] * 0.01f; c.ens.eTone = 3000.0f * std::exp2(p[kenstone] * 0.026f);
        c.bent = pick(p[kbent], 2) == 1; c.rom = pick(p[kb_rom], 3);
        c.cross = p[kb_cross] * 0.01f; c.leak = p[kb_leak] * 0.01f; c.howl = p[kb_howl] * 0.01f; c.starve = p[kb_starve] * 0.01f; c.xtal = p[kb_xtal] * 0.01f; c.rot = p[kb_rot] * 0.01f;
    }
    Fx::Set effects(const float* p) const {
        Fx::Set s{};
        static const float beats[] = {0.25f, 1.0f / 3, 0.5f, 0.75f, 1.0f, 1.5f, 2.0f};
        s.pMix = p[kpmix] * 0.01f; s.pRate = p[kprate]; s.pFb = p[kpfb] * 0.0085f; s.pCol = p[kpcol] * 0.01f;
        s.drive = p[kdrive] * 0.01f; s.width = p[kwide] * 0.01f;
        s.dMix = p[kdmix] * 0.01f;
        s.dSamples = clampf(beats[pick(p[kdtime], 7)] * 60.0f / eng.c.bpm * sr, 64.0f, Fx::kDl - 4.0f);
        s.dFb = p[kdfb] * 0.01f; s.dTone = p[kdtone] * 0.01f;
        s.rMix = p[krmix] * 0.01f * 0.9f; s.rSize = p[krsize] * 0.01f; s.rDamp = p[krdamp] * 0.01f; s.rMod = p[krmod] * 0.01f;
        s.low = db(p[klow]) - 1.0f; s.high = db(p[khigh]) - 1.0f;
        s.volume = db(p[kvolume]);
        return s;
    }

    void midi(const mpc::MidiEvent& e) {
        int ch = e.channel();
        Controls& k = eng.ctrl[ch];
        if (e.isNoteOn()) { eng.noteOn(ch, e.note(), e.velocity()); return; }
        if (e.isNoteOff()) { eng.noteOff(ch, e.note()); return; }
        if (e.isPitchBend()) k.bend = e.pitchBend() / 8192.0f;
        if (e.isAftertouch()) k.pressure = e.data[1] / 127.0f;
        if (e.isController()) {
            int cc = e.controller();
            float x = e.controllerValue() / 127.0f;
            if (cc == 1) k.wheel = x;
            if (cc == 64) { bool was = k.pedal; k.pedal = x >= 0.5f; if (was && !k.pedal) eng.pedalUp(ch); }
            if (cc == 121) { bool was = k.pedal; k = Controls{}; if (was) eng.pedalUp(ch); }
            if (cc == 123 || cc == 120) eng.allOff(ch, cc == 120);
        }
    }

    // ---- the live picture: audio thread, once a block, bounded ---------------------------------------------
    void show(int frames) {
        float now[kShow] = {0};
        float most = 0;
        for (int i = 0; i < 16; i++) { now[i] = eng.bars[i] < 0.02f ? 0.0f : sat(0.62f + 0.17f * std::log2(eng.bars[i])); most = std::max(most, now[i]); }
        now[keyes - kSound] = sat(0.12f + 0.95f * most);
        now[kbulb - kSound] = voiceIn.active() ? sat(0.35f + 2 * eng.peakIn) : synthIn.active() ? 0.35f : 0.0f;
        const int word = eng.who() == 1 && eng.say.running && eng.say.word >= 0 && eng.say.word < 8 ? eng.say.script.id[eng.say.word] + 1 : 0;
        const float rate = std::min(1.0f, frames / (0.035f * sr));
        for (int j = 0; j < kShow; j++) lamp[j] += rate * (now[j] - lamp[j]);
        if (liveQuiet > 0) { liveQuiet -= frames; return; }
        if (liveNext == 0) { if ((liveClock -= frames) > 0) return; liveClock = int(sr / 12); }
        int sent = 0;
        for (; liveNext < kShow && sent < 8; liveNext++) {
            const int j = liveNext, id = kSound + j, n = id < keyes ? BARS : id < kcursor ? EYES : CURSOR;
            const int want = id == kcursor ? word : int(sat(lamp[j]) * (n - 1) + 0.5f);
            if (want == shown[j]) continue;
            shown[j] = want;
            set(id, want / float(n - 1));
            notifyHostParameterChanged(id);
            sent++;
        }
        if (liveNext >= kShow) liveNext = 0;
    }

  public:
    Voxbotz() : mpc::Plugin(infoForHost()), micL(kMaxBlock, 0.0f), micR(kMaxBlock, 0.0f), trL(kMaxBlock, 0.0f), trR(kMaxBlock, 0.0f), staged(4) {
        tables();                                      // build the wave tables now, not in process()
        bank();
        std::fill(shown, shown + kShow, -1);
    }
    // the takes travel with the project: "VBT1", then for each of four: frames (u16), the frames
    void saveExtraState(std::vector<uint8_t>& out) override {
        out.insert(out.end(), {'V', 'B', 'T', '1'});
        const bool fromStage = stagedReady.load(std::memory_order_acquire) != 0;
        for (int i = 0; i < 4; i++) {
            const Take& t = fromStage ? staged[size_t(i)] : eng.takes[i];
            const int n = std::max(0, std::min(kTakeFrames, t.len));
            out.push_back(uint8_t(n & 255)); out.push_back(uint8_t(n >> 8));
            out.insert(out.end(), t.d, t.d + size_t(n) * kTakeStep);
        }
    }
    void loadExtraState(const uint8_t* d, size_t size) override {
        stagedReady.store(0, std::memory_order_release);
        for (auto& t : staged) t.len = 0;
        if (size >= 4 && !std::memcmp(d, "VBT1", 4)) {
            size_t at = 4;
            for (int i = 0; i < 4 && at + 2 <= size; i++) {
                const size_t n = size_t(d[at]) | size_t(d[at + 1]) << 8; at += 2;
                if (n > size_t(kTakeFrames) || at + n * kTakeStep > size) break;
                std::memcpy(staged[size_t(i)].d, d + at, n * kTakeStep); staged[size_t(i)].len = int(n); at += n * kTakeStep;
            }
        }
        stagedReady.store(1, std::memory_order_release);
    }
    bool formatValue(int index, float value, std::string& out) override {
        if (index >= kSound) { out.clear(); return true; }               // pictures: no text
        char b[24];
        static const char* const vowels[] = {"Oo", "Oh", "Ah", "Eh", "Ee"};
        switch (index) {
        case kvowel: {
            const float x = value * 0.04f; int i = std::min(4, std::max(0, int(x + 1e-3f))), q = i < 4 ? int((x - i) * 100 + 0.5f) : 0;
            if (q >= 100) { q = 0; i++; }
            if (q < 1) std::snprintf(b, sizeof(b), "%s", vowels[i]); else std::snprintf(b, sizeof(b), "%s +%d", vowels[i], q);
            out = b; return true;
        }
        case kcsize: { int v = whole(value); if (v == 0) out = "Adults"; else { std::snprintf(b, sizeof(b), "%s %d", v < 0 ? "Giants" : "Kids", std::abs(v)); out = b; } return true; }
        case kwidth: { int v = whole(value); if (v == 50) out = "Classic"; else { std::snprintf(b, sizeof(b), "%s %d", v < 50 ? "Thin" : "Wide", std::abs(v - 50) * 2); out = b; } return true; }
        case koctave: case ko1oct: { if (whole(value) == 0) out = "0"; else { std::snprintf(b, sizeof(b), "%+d", whole(value)); out = b; } return true; }
        case krec: {
            if (value < 0.5f) out = "Off"; else if (!voiceIn.active()) out = "No Track"; else out = "Rec";
            return true;
        }
        case ktake: {
            const int i = pick(value, 4), n = stagedReady.load() ? staged[size_t(i)].len : eng.takes[i].len;
            if (n < 4) std::snprintf(b, sizeof(b), "%d empty", i + 1); else std::snprintf(b, sizeof(b), "%d  %.1f s", i + 1, n * 0.01);
            out = b; return true;
        }
        default: break;
        }
        if (index >= kl1 && index <= kl16 && value <= -35.9f) { out = "Off"; return true; }
        // the MPC shows only this text, never the unit beside it: so the unit goes in the text
        const std::string u = unitOf[index];
        if (u.empty()) return false;
        if (u == "ms" && value >= 999.5f) { std::snprintf(b, sizeof(b), value >= 9999.5f ? "%.1f s" : "%.2f s", value * 0.001); out = b; return true; }
        out = param(index).display(value) + " " + u;
        return true;
    }
    void prepare(double, int) override { reset(); }
    void reset() override { clear.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override {
        if (ctx.numOutputs < 1 || ctx.numFrames < 1) return;
        float p[Count];
        for (int j = 0; j < Count; j++) {
            float x = get(j);
            p[j] = std::isfinite(x) ? x : param(j).def;
        }
        float rate = ctx.sampleRate >= 16000 && ctx.sampleRate <= 192000 ? float(ctx.sampleRate) : 44100;
        const bool wipe = clear.exchange(false, std::memory_order_acq_rel) || sr != rate;
        if (wipe) sr = rate;
        derive(p, ctx);
        if (stagedReady.exchange(0, std::memory_order_acq_rel)) for (int i = 0; i < 4; i++) { const Take& t = staged[size_t(i)]; std::memcpy(eng.takes[i].d, t.d, size_t(t.len) * kTakeStep); eng.takes[i].len = t.len; }
        if (wipe) {
            fx.sr = sr;
            fx.clear();
            eng.clear();
            volume = 0;
            std::fill(shown, shown + kShow, -1);
            std::fill(lamp, lamp + kShow, 0.0f);
            liveQuiet = int(2 * sr); liveNext = 0;
        }
        eng.spell();
        Fx::Set s = effects(p);
        const float volumeTarget = s.volume;
        if (volume <= 0) volume = volumeTarget;
        const int heard = std::min(ctx.numFrames, kMaxBlock);
        voiceIn.read(bus.lane(0), micL.data(), micR.data(), heard);
        synthIn.read(bus.lane(1), trL.data(), trR.data(), heard);
        eng.earOn = voiceIn.active();
        // where in the song we are, for the stutter, the beat and the motion
        if (ctx.transport.playing && ctx.transport.ppqValid) eng.beatPos = ctx.transport.ppqPos;
        const double perSample = eng.c.bpm / (60.0 * sr);
        int event = 0, done = 0;
        while (done < ctx.numFrames) {
            while (event < ctx.numMidiEvents && ctx.midi[event].sampleOffset <= done) midi(ctx.midi[event++]);
            int n = std::min(TICK, ctx.numFrames - done);
            if (event < ctx.numMidiEvents) n = std::min(n, std::max(1, ctx.midi[event].sampleOffset - done));
            float l[TICK], r[TICK], m[TICK] = {0}, t[TICK] = {0};
            for (int i = 0; i < n; i++) if (done + i < heard) { m[i] = 0.5f * (micL[size_t(done + i)] + micR[size_t(done + i)]); t[i] = 0.5f * (trL[size_t(done + i)] + trR[size_t(done + i)]); }
            for (int i = 0; i < n; i++) { m[i] = clampf(std::isfinite(m[i]) ? m[i] : 0.0f, -4.0f, 4.0f); t[i] = clampf(std::isfinite(t[i]) ? t[i] : 0.0f, -4.0f, 4.0f); }
            eng.process(m, t, l, r, n);
            eng.beatPos += perSample * n;
            if (eng.recDone) { set(krec, 0); notifyHostParameterChanged(krec); eng.recDone = false; }        // the take is full: the switch goes back
            fx.phaser(l, r, n, s);
            volume += (volumeTarget - volume) * std::min(1.0f, n / (0.01f * sr));
            s.volume = volume;
            fx.process(l, r, n, s);
            for (int i = 0; i < n; i++) {
                ctx.outputs[0][done + i] = l[i];
                if (ctx.numOutputs > 1) ctx.outputs[1][done + i] = r[i];
            }
            done += n;
        }
        while (event < ctx.numMidiEvents) midi(ctx.midi[event++]);
        show(ctx.numFrames);
    }
};
GC_PLUGIN_ENTRY(Voxbotz)
