// Shared by the probes: runs the real plugin class with no host, block by block.
#pragma once
#define GC_PLUGIN_ENTRY(X)
#define VB_BUS_PRIVATE
#include "../src/Voxbotz.cpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
using E = mpc::MidiEvent;
using Clock = std::chrono::steady_clock;
static int failures = 0;
static void check(bool ok, const char* label) { if (!ok) { std::printf("FAIL %s\n", label); ++failures; } }
static void must(bool ok, const char* label) { if (!ok) { std::printf("FAIL %s\n", label); std::exit(1); } }
static Voxbotz* plugin;
static float L[512], R[512], *out[] = {L, R};
static double rate = 44100, spent = 0, bpm = 120, ppq = 0;
static bool playing = false, record = false;
static long rendered = 0;
static std::vector<float> tape;      // mono sum, when recording
static std::vector<float> tapeR;
// the insert, played by the probe: writes lane 0 (voice) or 1 (synth) of the real bus before every block
static Bus* sendBus = nullptr; static BusWriter sendW; static std::vector<float> feed[2]; static size_t feedAt[2] = {0, 0}; static bool feeding[2] = {false, false};
static void block(int n, std::initializer_list<E> events = {}) {
    for (int k = 0; k < 2; k++) if (feeding[k]) {
        float x[512]; for (int i = 0; i < n; i++) x[i] = feed[k].empty() ? 0.0f : feed[k][(feedAt[k] + size_t(i)) % feed[k].size()];
        feedAt[k] += size_t(n); sendW.write(sendBus->lane(k), x, x, n);
    }
    mpc::ProcessContext c;
    c.outputs = out; c.numOutputs = 2; c.numFrames = n;
    c.midi = events.begin(); c.numMidiEvents = int(events.size());
    c.sampleRate = rate;
    c.transport.valid = true; c.transport.tempoValid = true; c.transport.bpm = bpm;
    c.transport.playing = playing; c.transport.ppqValid = playing; c.transport.ppqPos = ppq;
    auto start = Clock::now();
    plugin->process(c);
    spent += std::chrono::duration<double>(Clock::now() - start).count();
    rendered += n;
    if (playing) ppq += n * bpm / (60.0 * rate);
    for (int j = 0; j < n; j++) {
        must(std::isfinite(L[j]) && std::isfinite(R[j]), "finite");
        must(std::fabs(L[j]) <= 1.0f && std::fabs(R[j]) <= 1.0f, "bounded");
        if (record) { tape.push_back(L[j]); tapeR.push_back(R[j]); }
    }
}
static void run(double sec) { for (long n = long(sec * rate); n > 0; n -= 256) block(int(std::min(256L, n))); }
static void fresh(int program = 0) {
    delete plugin;
    plugin = new Voxbotz();
    plugin->prepare(rate, 512);
    plugin->setProgram(program);
    plugin->reset();
    playing = false; ppq = 0; feeding[0] = feeding[1] = false; feedAt[0] = feedAt[1] = 0;
    tape.clear(); tapeR.clear(); record = false;
}
static void setp(int id, float v) { plugin->set(id, v); }
static void on(int n, int v = 100) { block(64, {E{0, {uint8_t(0x90), uint8_t(n), uint8_t(v)}}}); }
static void off(int n) { block(64, {E{0, {uint8_t(0x80), uint8_t(n), uint8_t(0)}}}); }
static int wordId(const char* w) { for (int i = 0; i < NWORDS; i++) if (!std::strcmp(wordNames[i], w)) return i; std::printf("no word %s\n", w); std::exit(1); }
static void words(std::initializer_list<const char*> l) { int i = 0; for (auto w : l) setp(kw1 + i++, float(wordId(w))); for (; i < 8; i++) setp(kw1 + i, 0); }
static double rms(const std::vector<float>& x, size_t a = 0, size_t b = size_t(-1)) { b = std::min(b, x.size()); double s = 0; for (size_t i = a; i < b; i++) s += double(x[i]) * x[i]; return b > a ? std::sqrt(s / double(b - a)) : 0; }
static void wav(const std::string& path, bool stereo = true) {
    FILE* f = std::fopen(path.c_str(), "wb");
    must(f, "wav file");
    const int ch = stereo ? 2 : 1;
    uint32_t bytes = uint32_t(tape.size() * 2 * ch), sr = uint32_t(rate);
    auto u32 = [&](uint32_t v) { std::fwrite(&v, 4, 1, f); };
    auto u16 = [&](uint16_t v) { std::fwrite(&v, 2, 1, f); };
    std::fwrite("RIFF", 4, 1, f); u32(36 + bytes); std::fwrite("WAVEfmt ", 8, 1, f); u32(16); u16(1); u16(uint16_t(ch));
    u32(sr); u32(sr * 2 * ch); u16(uint16_t(2 * ch)); u16(16); std::fwrite("data", 4, 1, f); u32(bytes);
    for (size_t i = 0; i < tape.size(); i++) {
        auto put = [&](float s) { int16_t v = int16_t(std::lround(clampf(s, -1, 1) * 32767)); std::fwrite(&v, 2, 1, f); };
        if (stereo) { put(tape[i]); put(tapeR[i]); } else put(0.5f * (tape[i] + tapeR[i]));
    }
    std::fclose(f);
}
#include "readwav.h"
