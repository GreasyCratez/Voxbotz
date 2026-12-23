// End-to-end check of the REAL Voxbotz and Voxbotz Send libraries, driven through the VST2 interface the way the MPC
// drives them: separate libraries in one process, joined only by the shared memory of src/vb_bus.h. Windows and Linux.
//   plugin_e2e <voxbotz library> <voxbotz-send library>
#include "mpc_vst2_abi.h"
#include "vb_params.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#ifdef _WIN32
#include <windows.h>
static void* sym(const char* path) { HMODULE h = LoadLibraryA(path); return h ? (void*)GetProcAddress(h, "VSTPluginMain") : nullptr; }
#else
#include <dlfcn.h>
static void* sym(const char* path) { void* h = dlopen(path, RTLD_NOW | RTLD_LOCAL); if (!h) std::printf("%s\n", dlerror()); return h ? dlsym(h, "VSTPluginMain") : nullptr; }
#endif
static VstIntPtr host(AEffect*, VstInt32 op, VstInt32, VstIntPtr, void*, float) { return op == 1 ? 2400 : 0; }
typedef AEffect* (*Main)(audioMasterCallback);
static int fails = 0, passes = 0;
#define CHECK(c, ...) do { std::printf("%s ", (c) ? "  ok  " : "  FAIL"); std::printf(__VA_ARGS__); std::printf("\n"); if (c) ++passes; else ++fails; } while (0)
static AEffect *synth, *sendA, *sendB;
static double ph[2]; static bool runA = false, runB = false; static float il[512], ir[512], ol[512], orr[512];
static std::vector<float> tape, dry;
static AEffect* make(const char* path) {
    Main m = (Main)sym(path); if (!m) { std::printf("cannot load %s\n", path); std::exit(1); }
    AEffect* e = m(host); e->dispatcher(e, effOpen, 0, 0, nullptr, 0); e->dispatcher(e, effSetSampleRate, 0, 0, nullptr, 44100.0f);
    e->dispatcher(e, effSetBlockSize, 0, 512, nullptr, 0); e->dispatcher(e, effMainsChanged, 0, 1, nullptr, 0); return e;
}
static void sendBlock(AEffect* e, int k, double f, int n) {
    for (int i = 0; i < n; ++i) { ph[k] += f / 44100; ph[k] -= std::floor(ph[k]); il[i] = ir[i] = 0.25f * float(2 * ph[k] - 1); }
    float* io[2] = {il, ir}; e->processReplacing(e, io, io, n); dry.insert(dry.end(), il, il + n);
}
static void run(double sec, int n = 128, bool sendFirst = true) {
    for (int k = int(sec * 44100 / n); k > 0; --k) {
        if (sendFirst) { if (runA) sendBlock(sendA, 0, 130, n); if (runB) sendBlock(sendB, 1, 98, n); }
        float *out[2] = {ol, orr}, *none[2] = {nullptr, nullptr}; synth->processReplacing(synth, none, out, n); tape.insert(tape.end(), ol, ol + n);
        if (!sendFirst) { if (runA) sendBlock(sendA, 0, 130, n); if (runB) sendBlock(sendB, 1, 98, n); }
    }
}
static void fresh() { tape.clear(); dry.clear(); }
static double rms(const std::vector<float>& x) { double s = 0; for (float v : x) s += double(v) * v; return x.empty() ? 0 : std::sqrt(s / double(x.size())); }
static void key(int status, int note) { VstMidiEvent e{}; e.type = 1; e.byteSize = sizeof(e); e.midiData[0] = char(status); e.midiData[1] = char(note); e.midiData[2] = 100; VstEvents v{}; v.numEvents = 1; v.events[0] = reinterpret_cast<VstEvent*>(&e); synth->dispatcher(synth, effProcessEvents, 0, 0, &v, 0); }
static void put(AEffect* e, int id, float v) { e->setParameter(e, id, v); }
int main(int argc, char** argv) {
    if (argc < 3) return 2;
    synth = make(argv[1]); sendA = make(argv[2]); sendB = make(argv[2]);
    enum { LEVEL, LOWCUT, SQUEEZE, TO, THRU, SEND };
    put(synth, vb::krmix, 0); put(synth, vb::kens, 0);
    for (int id : {vb::ko2lev, vb::kfat, vb::knoise, vb::ksub, vb::kinflect}) put(synth, id, 0);      // one steady oscillator: any dip is a gap in the bus, not two oscillators beating
    run(0.5); fresh(); run(0.5); CHECK(rms(tape) < 1e-5, "silent with nothing played");
    key(0x90, 50); fresh(); run(1); CHECK(rms(tape) > 0.01, "alone, a key speaks a word (%.3f)", rms(tape)); key(0x80, 50); run(1.5);
    runA = true; run(0.5); fresh(); run(0.5); CHECK(rms(tape) < 1e-4, "a track is sent, no key: silent"); CHECK(rms(dry) < 1e-4, "Thru off: the track itself is silent");
    for (int n : {32, 128, 512}) for (bool first : {true, false}) {
        key(0x90, 50); run(0.3, n, first); fresh(); run(1, n, first); double gap = 1; for (size_t i = 0; i + 2048 < tape.size(); i += 2048) gap = std::fmin(gap, rms(std::vector<float>(tape.begin() + long(i), tape.begin() + long(i) + 2048)));
        CHECK(gap > 0.85 * rms(tape) && rms(tape) > 0.01, "the track opens the keys, block %d, send %s (%.3f, quietest %.3f)", n, first ? "first" : "last", rms(tape), gap); key(0x80, 50); run(0.8, n, first); }
    put(sendA, THRU, 1); run(0.2); fresh(); run(0.3); CHECK(rms(dry) > 0.1, "Thru on: the track sounds"); put(sendA, THRU, 0);
    put(sendB, TO, 1); runB = true; put(synth, vb::kcsrc, 0.5f); run(0.5); fresh(); run(1); CHECK(rms(tape) > 0.005, "one track speaks through another, no key (%.3f)", rms(tape));
    put(sendA, SEND, 0); put(sendB, SEND, 0); run(1.5); fresh(); run(0.5); CHECK(rms(tape) < 2e-3, "Send off: silent (%.5f)", rms(tape));
    put(synth, vb::kcsrc, 0); key(0x90, 50); fresh(); run(1); CHECK(rms(tape) > 0.01, "and the words are back (%.3f)", rms(tape));
    for (AEffect* e : {sendA, sendB, synth}) { e->dispatcher(e, effMainsChanged, 0, 0, nullptr, 0); e->dispatcher(e, effClose, 0, 0, nullptr, 0); }
    std::printf("%d passed, %d failed\n", passes, fails); return fails != 0;
}
