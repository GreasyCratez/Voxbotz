// Voxbotz's own voice: a speech ROM, read like the talking toys of 1980 read theirs. No sound is stored, only mouth
// shapes: every 10 ms, how far each of the 24 bands is open (vb_rom.h, made by tools/speech_rom.cpp). The vocoder never
// needs sound from the robot, so words can be slowed down, held, frozen, shifted and read from the wrong address for
// free. The live voice and the recorded takes arrive as the same kind of frame.
#pragma once
#include "vb_dsp.h"
#include "vb_rom.h"

namespace vb {

constexpr float kBandLo = 115.0f, kBandHi = 8800.0f;
inline float bandHz(float k) { return kBandLo * std::pow(kBandHi / kBandLo, k / float(NB - 1)); }

struct Frame {
    float g[NB]{};                  // how far each band is open
    float u = 0;                    // how much of the sound is hiss (0 voice .. 1 all S)
    float pitch = 0;                // the tune of the voice, semitones from its middle
    float note = 45;                // the note it is spoken at (live voice: tracked)
    float voiced = 0, level = 0;
    float f[3] = {500, 1400, 2500}, a = 0;      // formants, for the talk box
};

// |H| of a mouth at one frequency: three formants and a fixed fourth (the choir and the sung vowels).
inline float mouthGain(float hz, const float* f, float sharp) {
    float h = 1;
    for (int i = 0; i < 4; i++) {
        const float F = i < 3 ? f[i] : 3500.0f, bw = std::max(50.0f + 0.055f * F, 0.13f * F) * sharp;
        const float a = F * F - hz * hz;
        h *= F * F / std::sqrt(a * a + bw * bw * hz * hz);
    }
    return h;
}

// A stored frame: 24 band levels (logarithmic), hiss, tune, level.
constexpr int kStep = NB + 3;
inline uint8_t pack(float g) { return uint8_t(clampf((std::log2(g + 0.0009765625f) + 10.0f) * 18.0f + 0.5f, 0.0f, 255.0f)); }
inline float unpack(uint8_t v) {
    static const struct T { float t[256]; T() { for (int i = 0; i < 256; i++) t[i] = i ? std::exp2(float(i) / 18.0f - 10.0f) - 0.0009765625f : 0.0f; } } lut;
    return lut.t[v];
}
inline void unpackFrame(const uint8_t* x, const uint8_t* y, float q, Frame& f) {       // between two stored frames
    for (int k = 0; k < NB; k++) f.g[k] = lerp(unpack(x[k]), unpack(y[k]), q);
    f.u = lerp(x[NB], y[NB], q) / 255; f.pitch = (lerp(x[NB + 1], y[NB + 1], q) - 128) / 8; f.level = lerp(x[NB + 2], y[NB + 2], q) / 255;
    f.voiced = f.level * (1 - f.u); f.note = 45 + f.pitch; f.a = 1.4f * f.level;
}

// Up to eight words in a row. Built on the audio thread when a word knob turns: a few numbers, nothing is copied.
struct Script {
    int n = 0, words = 0, id[8]{}, from[8]{}, len[8]{}, hold[8]{}, first[9]{};      // first: the word's place in the sentence, in frames
    static constexpr int kGap = 4;
    void build(const int* w8) {
        n = words = 0;
        for (int w = 0; w < 8; w++) {
            const int i = std::max(0, std::min(NWORDS - 1, w8[w]));
            if (i == 0) continue;
            id[words] = w; from[words] = int(romAt[i]); len[words] = int(romAt[i + 1] - romAt[i]); hold[words] = romHold[i];
            first[words] = n; n += len[words] + kGap; words++;
        }
        first[words] = n;
    }
    int wordAt(int pos) const { int w = 0; while (w + 1 < words && pos >= first[w + 1]) w++; return w; }
    const uint8_t* frame(int pos) const {                                             // nullptr: the gap between two words
        if (words == 0 || pos < 0 || pos >= n) return nullptr;
        const int w = wordAt(pos), k = pos - first[w];
        return k < len[w] ? rom + size_t(from[w] + k) * kStep : nullptr;
    }
};

struct Speaker {
    Script script;
    double pos = 0; bool running = false, waiting = false;                // waiting: standing on a held vowel
    int nextWord = 0, word = -1;
    uint32_t rng = 4711;
    Frame now; float tune = 0, chunk = 0; int jump = 0;
    void clear() { pos = 0; running = waiting = false; nextWord = 0; word = -1; now = Frame{}; tune = 0; chunk = 0; jump = 0; }
    void startWord(int w) {
        if (!script.words) { running = false; word = -1; return; }
        w %= script.words;
        pos = script.first[w]; word = w; running = true; waiting = false; nextWord = w + 1; chunk = 0; jump = 0;
    }
    void rebuilt() { if (pos >= script.n) { pos = 0; running = false; } if (word >= script.words) word = -1; }
    bool busy() const { return running && !waiting; }

    // mode 0 one word, 1 the sentence once, 2 / 3 round and round. held: a key is down. rate: 1 = as stored.
    // rot, rom: the BENT page's speech chip (0 = stock).
    void step(float dt, int mode, bool held, float rate, float slur, float diction, float rot, int romMode, Frame& out) {
        static const uint8_t shut[kStep] = {0};
        if (script.words == 0) running = false;
        if (running) {
            waiting = false;
            const float d = dt * 100.0f * rate;
            const int w = script.wordAt(int(pos)), stay = script.first[w] + script.hold[w];
            const bool lastWord = w == script.words - 1, holds = held && (mode == 0 || (mode == 1 && lastWord));
            pos += d;
            if (romMode == 0 && holds && pos >= stay && pos - d <= stay) { pos = stay; waiting = true; }
            else if (romMode == 1 && held && pos >= stay && pos - d <= stay) {         // the address counter resets early
                rng = rng * 1664525u + 1013904223u; pos = std::max(script.first[w], stay - 5 - int((rng >> 12) % 9u));
            } else if (romMode == 2) {                                                    // or jumps anywhere
                chunk += d;
                if (chunk >= 9) { chunk = 0; rng = rng * 1664525u + 1013904223u; pos = double((rng >> 8) % uint32_t(std::max(1, script.n))); if (!held && mode < 2) running = false; }
                if (pos >= script.n) pos = 0;
            }
            if (running && romMode != 2 && !waiting) {
                const bool wordOver = pos >= script.first[w + 1];
                if (wordOver && mode == 0) running = false;
                else if (pos >= script.n) { if (mode < 2) running = false; else pos = std::fmod(pos, double(script.n)); }
            }
            if (running) word = script.wordAt(int(pos)); else pos = 0;
        }
        const uint8_t *x = shut, *y = shut; float q = 0, line = 0;
        if (running) {
            int i = int(pos); q = float(pos - i);
            if (rot > 0) {                                   // Bit Rot: some addresses point at another sound
                const uint32_t h = hash32(uint32_t(i / 7) * 2654435761u + 7u);
                if (float(h >> 20) / 4096.0f < rot) { i = int((h & 0xffff) % uint32_t(std::max(1, script.n - 8))) + i % 7; }
            }
            if (const uint8_t* p = script.frame(i)) x = p;
            if (const uint8_t* p = script.frame(i + 1)) y = p;
            const float along = float(pos) / float(std::max(1, script.n));
            line = script.words > 1 && mode ? 1.8f - 3.6f * along - (word == script.words - 1 ? 1.4f : 0.0f) : 0.0f;
        }
        Frame f; f.pitch = 0;
        unpackFrame(x, y, q, f);
        if (x == shut && y == shut) f.pitch = now.pitch - tune;
        const float ks = slur <= 0.001f ? 1.0f : 1 - std::exp(-dt * std::max(0.25f, rate) / (0.002f * slur + 0.075f * slur * slur));
        if (diction != 0.5f) {                               // Diction: the peaks stand out, or sink into a mumble
            float top = 1e-6f; for (float g : f.g) top = std::max(top, g);
            const float e = (diction - 0.5f) * (diction > 0.5f ? 1.6f : 1.1f), it = 1.0f / top;
            for (float& g : f.g) if (g > 1e-5f) g = top * std::pow(g * it, 1 + e) * (1 + 0.35f * e);
        }
        for (int k = 0; k < NB; k++) now.g[k] += ks * (f.g[k] - now.g[k]);
        now.u += ks * (f.u - now.u); now.level += ks * (f.level - now.level);
        tune += (1 - std::exp(-dt / 0.05f)) * (line - tune);
        now.pitch = f.pitch + tune; now.note = 45 + now.pitch;
        now.voiced = now.level * (1 - now.u); now.a = 1.4f * now.level;
        out = now;
    }
};

} // namespace vb
