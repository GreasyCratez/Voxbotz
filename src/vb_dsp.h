// Voxbotz shared DSP parts: maths, band-limited waves, filters, envelopes, the ensemble, and phaser / tone / echo / reverb.
// Our own code, taken over from the Velvetz string machine (MIT). No allocation outside the constructors.
#pragma once
#include "vb_params.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>

namespace vb {
constexpr int TICK = 64, MAXV = 12, TN = 2048, NLEV = 17, NB = 24;
constexpr int W_SAW = 0, W_TRI = 1, W_BUZZ = 2, W_ORGAN = 3, NWAVE = 4;
constexpr float kPi = 3.14159265358979f, kTwoPi = 6.28318530717959f;
typedef std::array<float, Count> Patch;

inline float clampf(float x, float lo, float hi) { return x < hi ? (x > lo ? x : lo) : hi; } // NaN comes out as hi
inline float sat(float x) { return clampf(x, 0.0f, 1.0f); }
inline float lerp(float a, float b, float t) { return a + t * (b - a); }
inline float softClip(float x) {
    x = clampf(x, -1.5f, 1.5f);
    return x - (4.0f / 27.0f) * x * x * x; // reaches 1.0 at 1.5, slope 1 at 0
}
inline float fastSin(float phase01) { // sin(2 pi phase), parabolic, within about 0.1 %
    float x = phase01 - std::floor(phase01);
    x = 2.0f * x - 1.0f;
    float y = 4.0f * x * (1.0f - std::fabs(x));
    return -(0.225f * (y * std::fabs(y) - y) + y);
}
inline uint32_t hash32(uint32_t x) {
    x ^= x >> 16; x *= 0x7feb352dU; x ^= x >> 15; x *= 0x846ca68bU; x ^= x >> 16;
    return x;
}
inline float hashBi(uint32_t x) { return float(hash32(x) >> 8) * (2.0f / 16777216.0f) - 1.0f; }   // -1..1
inline float envCoef(float ms, float sr) { return 1.0f - std::exp(-float(TICK) / (sr * 0.001f * ms * 0.35f)); }
inline float polar(uint32_t& r) { r = r * 1664525u + 1013904223u; return float(r >> 8) * (2.0f / 16777216.0f) - 1.0f; }


inline float harmonic(int w, int n) {
    const float x = float(n);
    switch (w) {
    case W_SAW: return 1 / x;
    case W_TRI: return (n & 1) ? ((n & 2) ? -1.0f : 1.0f) / (x * x) : 0.0f;
    case W_BUZZ: return 1.0f / (1.0f + x / 60.0f);                     // nearly every harmonic alike: a throat's own buzz, the clearest speaker
    default: { static const float d[17] = {0, 1, 0.8f, 0.5f, 0.55f, 0, 0.28f, 0, 0.36f, 0, 0, 0, 0.12f, 0, 0, 0, 0.16f}; return n < 17 ? d[n] : 0.0f; }
    }
}
struct Tables {
    std::vector<float> data;                 // [wave][level][TN + 1]
    const float* at(int w, int lev) const { return data.data() + (size_t(w) * NLEV + size_t(lev)) * (TN + 1); }
    static int harmonics(int lev) { return std::max(1, int(256.0f * std::exp2(-0.5f * lev) + 0.5f)); }
    static int level(float inc) { return std::min(NLEV - 1, std::max(0, int(std::ceil(2.0f * std::log2(std::max(1e-6f, 256.0f * inc / 0.45f)))))); }
    Tables() : data(size_t(NWAVE) * NLEV * (TN + 1), 0.0f) {
        std::vector<float> s(TN);
        for (int i = 0; i < TN; i++) s[i] = float(std::sin(2 * 3.14159265358979323846 * i / TN));
        for (int w = 0; w < NWAVE; w++) {
            float amp[257], power = 0;
            for (int n = 1; n <= 256; n++) { amp[n] = harmonic(w, n); if (n <= 32) power += amp[n] * amp[n]; }
            const float g = 0.5f / std::sqrt(power);
            // from the fewest harmonics up: each level adds to the one before it
            std::vector<float> sum(TN, 0.0f);
            int have = 0;
            for (int lev = NLEV - 1; lev >= 0; lev--) {
                for (int n = have + 1, last = harmonics(lev); n <= last; n++) {
                    have = n;
                    if (amp[n] == 0) continue;
                    const float a = amp[n] * g;
                    for (int i = 0; i < TN; i++) sum[size_t(i)] += a * s[size_t((i * n) & (TN - 1))];
                }
                float* out = data.data() + (size_t(w) * NLEV + size_t(lev)) * (TN + 1);
                std::copy(sum.begin(), sum.end(), out);
                out[TN] = out[0];
            }
        }
    }
};
inline const Tables& tables() { static const Tables t; return t; }

// ---- filters -----------------------------------------------------------------------------------------------------------
struct Coef { float g = 0.1f, k = 1, d = 1; };
inline Coef coef(float hz, float q, float sr) {
    Coef c;
    c.g = std::tan(kPi * clampf(hz, 15.0f, 0.45f * sr) / sr);
    c.k = 1.0f / q;
    c.d = 1.0f / (1.0f + c.g * (c.g + c.k));
    return c;
}
struct Svf {
    float a = 0, b = 0;
    inline void run(const Coef& c, float x, float& lp, float& bp, float& hp) {
        hp = (x - (c.g + c.k) * a - b) * c.d;
        float v = c.g * hp;
        bp = v + a; a = v + bp;
        v = c.g * bp;
        lp = v + b; b = v + lp;
    }
    inline float low(const Coef& c, float x) { float l, m, h; run(c, x, l, m, h); return l; }
    inline float high(const Coef& c, float x) { float l, m, h; run(c, x, l, m, h); return h; }
    inline float band(const Coef& c, float x) { float l, m, h; run(c, x, l, m, h); return m * c.k; }     // 1 at the centre
};

struct Env {
    float lv = 0; int st = 0;              // 0 idle, 1 attack, 2 decay / sustain, 3 release
    void step(float atk, float dec, float sus, float rel) {
        if (st == 1) { lv += atk * (1.3f - lv); if (lv >= 1) { lv = 1; st = 2; } }
        else if (st == 2) lv += dec * (sus - lv);
        else if (st == 3) { lv += rel * (0 - lv); if (lv < 1e-3f) { lv = 0; st = 0; } }
    }
};

struct FreeLfo {
    float phase = 0, a = 0, b = 0; uint32_t n = 1;
    float step(float inc, int shape) {
        phase += inc;
        if (phase >= 1) { phase -= std::floor(phase); a = b; b = hashBi(n++ * 2654435761u); }
        const float p = phase;
        switch (shape) {
        case 0: return fastSin(p);
        case 1: return p < 0.25f ? 4 * p : p < 0.75f ? 2 - 4 * p : 4 * p - 4;
        case 2: return 1 - 2 * p;
        case 3: return p < 0.5f ? 1.0f : -1.0f;
        case 4: return b;
        default: { float t = p * p * (3 - 2 * p); return lerp(a, b, t); }
        }
    }
};

// ---- the ensemble: three delay lines, each a third of a turn apart ----------------------------------------------------
struct EnsCtl { float sr = 44100; int ens = 1; float eDepth = 0.6f, eRate = 1, eTone = 10000; };
struct Ensemble {
    EnsCtl c;
    static constexpr int kEn = 4096;
    std::vector<float> en[3];
    int enW = 0; float eSlow = 0, eFast = 0, eCh = 0, dNow[5] = {0, 0, 0, 0, 0}, wNow[4] = {0, 1, 0, 0};
    Coef eLp; Svf eIn[3], eOut[5];
    Ensemble() { for (auto& b : en) b.assign(kEn, 0.0f); }
    int mode() const { return c.ens == 4 ? 1 : c.ens; }
    void clear() {
        for (auto& b : en) std::fill(b.begin(), b.end(), 0.0f);
        for (auto& f : eIn) f = Svf{};
        for (auto& f : eOut) f = Svf{};
        for (auto& d : dNow) d = 0;
        for (int i = 0; i < 4; i++) wNow[i] = i == mode() ? 1.0f : 0.0f;
        eSlow = eFast = eCh = 0;
    }
    static inline float tapAt(const std::vector<float>& b, int w, float d) {
        int i = int(d); float f = d - i;
        float a = b[size_t((w - i) & (kEn - 1))], q = b[size_t((w - i - 1) & (kEn - 1))];
        return a + f * (q - a);
    }
    void ensemble(float in[3][TICK], float* L, float* R, int n) {
        const float ms = 0.001f * c.sr, inc = c.eRate * n / c.sr;
        eSlow += 0.62f * inc; eSlow -= std::floor(eSlow);
        eFast += 5.9f * inc; eFast -= std::floor(eFast);
        eCh += 0.45f * inc; eCh -= std::floor(eCh);
        const float dep = c.eDepth / 0.6f;               // Depth 60 % is the classic amount
        float to[5];
        const bool duo = c.ens == 2;
        for (int k = 0; k < 3; k++) {
            float s = duo ? (k == 1 ? 0.0f : (k ? -1.0f : 1.0f) * fastSin(eSlow * 1.0f)) : fastSin(eSlow + k / 3.0f);
            float f = duo ? (k == 1 ? 0.0f : (k ? -1.0f : 1.0f) * fastSin(eFast)) : fastSin(eFast + k / 3.0f);
            to[k] = ms * clampf(5.6f + dep * (1.75f * s + 0.17f * f), 0.4f, 40.0f);
        }
        to[3] = ms * clampf(8.5f + dep * 1.7f * fastSin(eCh), 0.4f, 40.0f);
        to[4] = ms * clampf(8.5f - dep * 1.7f * fastSin(eCh), 0.4f, 40.0f);
        if (dNow[0] <= 0) for (int k = 0; k < 5; k++) dNow[k] = to[k];
        eLp = coef(c.eTone, 0.75f, c.sr);
        const float q = 1 - std::exp(-n / (0.02f * c.sr));
        float wt[4];
        for (int k = 0; k < 4; k++) wt[k] = c.ens == 4 ? (k == 1 ? 0.72f : k == 3 ? 0.55f : 0.0f) : k == c.ens ? 1.0f : 0.0f;
        float w0[4], w1[4];
        for (int k = 0; k < 4; k++) { w0[k] = wNow[k]; wNow[k] += q * (wt[k] - wNow[k]); w1[k] = wNow[k]; }
        const bool useCh = w0[3] + w1[3] > 1e-4f, useTri = w0[1] + w1[1] + w0[2] + w1[2] > 1e-4f;
        for (int i = 0; i < n; i++) {
            const float t = float(i + 1) / n;
            for (int k = 0; k < 3; k++) en[k][size_t(enW)] = eIn[k].low(eLp, in[k][i]) + 1e-20f;
            float d[5] = {0, 0, 0, 0, 0};
            if (useTri) for (int k = 0; k < 3; k++) d[k] = eOut[k].low(eLp, tapAt(en[k], enW, lerp(dNow[k], to[k], t)));
            if (useCh) { d[3] = eOut[3].low(eLp, tapAt(en[0], enW, lerp(dNow[3], to[3], t))); d[4] = eOut[4].low(eLp, tapAt(en[2], enW, lerp(dNow[4], to[4], t))); }
            enW = (enW + 1) & (kEn - 1);
            const float x0 = in[0][i], x2 = in[2][i];
            const float off = lerp(w0[0], w1[0], t), tri = lerp(w0[1], w1[1], t), du = lerp(w0[2], w1[2], t), ch = lerp(w0[3], w1[3], t);
            L[i] = off * x0 + tri * (0.95f * d[0] + 0.62f * d[1] + 0.12f * d[2]) + du * (0.55f * x0 + 0.80f * d[0] - 0.35f * d[2]) + ch * (0.72f * x0 + 0.72f * d[3]);
            R[i] = off * x2 + tri * (0.95f * d[2] + 0.62f * d[1] + 0.12f * d[0]) + du * (0.55f * x2 + 0.80f * d[2] - 0.35f * d[0]) + ch * (0.72f * x2 + 0.72f * d[4]);
        }
        for (int k = 0; k < 5; k++) dNow[k] = to[k];
    }
};

// ---- phaser, old tape, tone, echo, reverb -------------------------------------------------------------------------------
struct Fx {
    static constexpr int kDl = 1 << 18, kRv = 16384, kTp = 4096;
    std::vector<float> dl[2], rv[8], ap[4], tp[2];
    int dlW = 0, rvW = 0, apW = 0, tpW = 0;
    float dlLp[2] = {0, 0}, rvLp[8] = {0}, rvPh = 0, lowS[2] = {0, 0}, highS[2] = {0, 0}, dlTime = 0, dc[2] = {0, 0};
    float phPh = 0, phZ[2][6] = {{0}, {0}}, phFb[2] = {0, 0}, phG[2] = {0, 0};
    float wowPh = 0, flPh = 0, wowD = 0, wowA = 0, wowB = 0, hissEnv = 0; uint32_t rng = 777;
    Svf wLp[2], wHp[2], hLp[2];
    float sr = 44100;
    Fx() {
        for (auto& b : dl) b.assign(kDl, 0.0f);
        for (auto& b : rv) b.assign(kRv, 0.0f);
        for (auto& b : ap) b.assign(2048, 0.0f);
        for (auto& b : tp) b.assign(kTp, 0.0f);
    }
    void clear() {
        for (auto& b : dl) std::fill(b.begin(), b.end(), 0.0f);
        for (auto& b : rv) std::fill(b.begin(), b.end(), 0.0f);
        for (auto& b : ap) std::fill(b.begin(), b.end(), 0.0f);
        for (auto& b : tp) std::fill(b.begin(), b.end(), 0.0f);
        dlLp[0] = dlLp[1] = lowS[0] = lowS[1] = highS[0] = highS[1] = dc[0] = dc[1] = 0;
        for (float& v : rvLp) v = 0;
        for (auto& a : phZ) for (float& z : a) z = 0;
        phFb[0] = phFb[1] = 0; dlTime = 0; wowD = 0; hissEnv = 0;
        for (int i = 0; i < 2; i++) wLp[i] = wHp[i] = hLp[i] = Svf{};
    }
    static float tap(const std::vector<float>& b, int w, float d, int mask) {
        int i = int(d);
        float f = d - i;
        float a = b[size_t((w - i) & mask)], c = b[size_t((w - i - 1) & mask)];
        return a + f * (c - a);
    }
    struct Set {
        float pMix, pRate, pFb, pCol, wow, worn, hiss, drive, width, dMix, dSamples, dFb, dTone, rMix, rSize, rDamp, rMod, low, high, volume;
    };
    // The phaser works on the strings and the choir only.
    void phaser(float* L, float* R, int n, const Set& s) {
        phPh += s.pRate * n / sr; phPh -= std::floor(phPh);
        float* ch[2] = {L, R};
        for (int q = 0; q < 2; q++) {
            float lfo = fastSin(phPh + 0.18f * q);
            float hz = 260.0f * std::exp2(3.6f * s.pCol + 1.35f * lfo);
            float w = std::tan(kPi * clampf(hz, 60.0f, 0.4f * sr) / sr), to = (w - 1) / (w + 1);
            if (s.pMix <= 0) { phG[q] = to; continue; }
            for (int i = 0; i < n; i++) {
                float g = lerp(phG[q], to, float(i + 1) / n), x = ch[q][i], y = x + s.pFb * phFb[q];
                for (int k = 0; k < 6; k++) { float o = g * y + phZ[q][k]; phZ[q][k] = y - g * o; y = o; }
                phFb[q] = softClip(y);
                ch[q][i] = x * (1 - 0.35f * s.pMix) + 0.85f * s.pMix * y;
            }
            phG[q] = to;
        }
    }
    void process(float* L, float* R, int n, const Set& s) {
        const float k = sr / 44100.0f;
        static const float len[8] = {1423, 1637, 1877, 2141, 2399, 2687, 2957, 3251};
        static const float apLen[4] = {347, 113, 397, 131};
        float scale = (0.45f + 0.75f * s.rSize) * k;
        float t60 = 0.5f * std::pow(24.0f, s.rSize);
        float fb[8];
        for (int i = 0; i < 8; i++) fb[i] = std::pow(10.0f, -3.0f * len[i] * scale / (sr * t60));
        float damp = 0.08f + 0.8f * (1 - s.rDamp) * (1 - s.rDamp);
        damp = 1.0f - std::exp(-damp * 3.0f * 44100.0f / sr);
        float dCoef = 1.0f - std::exp(-kTwoPi * (300.0f * std::pow(40.0f, s.dTone)) / sr);
        float lowC = 1.0f - std::exp(-kTwoPi * 180.0f / sr), highC = 1.0f - std::exp(-kTwoPi * 4200.0f / sr);
        float dcC = 1.0f - std::exp(-kTwoPi * 12.0f / sr);
        float drv = 1.0f + 5.0f * s.drive * s.drive, comp = 1.0f / (1.0f + 1.6f * s.drive * s.drive);
        // old tape: a slow uneven wow, a faster flutter, the top and bottom gone, hiss that breathes with the music
        wowPh += 0.55f * n / sr;
        if (wowPh >= 1) { wowPh -= 1; wowA = wowB; wowB = hashBi(rng += 7919u); }
        flPh += 6.7f * n / sr; flPh -= std::floor(flPh);
        float e = wowPh * wowPh * (3 - 2 * wowPh);
        float wowTo = 0.001f * sr * (0.6f + s.wow * s.wow * (5.5f + 3.2f * lerp(wowA, wowB, e) + 1.7f * fastSin(wowPh) + 0.10f * fastSin(flPh)));
        if (wowD <= 0) wowD = wowTo;
        const bool tape = s.worn > 0;
        const Coef cL = coef(15000.0f * std::exp2(-2.5f * s.worn), 0.8f, sr), cH = coef(20.0f * std::exp2(3.6f * s.worn), 0.7f, sr), cN = coef(5200, 0.6f, sr);
        if (dlTime <= 0) dlTime = s.dSamples;
        const float wow0 = wowD;
        for (int i = 0; i < n; i++) {
            float l = L[i], r = R[i];
            dc[0] += dcC * (l - dc[0]); dc[1] += dcC * (r - dc[1]);
            l -= dc[0]; r -= dc[1];
            tp[0][size_t(tpW)] = l; tp[1][size_t(tpW)] = r;
            if (s.wow > 0) { float d = lerp(wow0, wowTo, float(i + 1) / n); l = tap(tp[0], tpW, d, kTp - 1); r = tap(tp[1], tpW, d, kTp - 1); }
            tpW = (tpW + 1) & (kTp - 1);
            float mid = 0.5f * (l + r), side = 0.5f * (l - r) * s.width;
            hissEnv += (std::fabs(mid) > hissEnv ? 0.002f : 0.00004f) * (std::fabs(mid) - hissEnv);
            l = mid + side; r = mid - side;
            if (s.hiss > 0) {
                float h = 0.16f * s.hiss * s.hiss * std::min(0.35f, hissEnv);
                l += h * hLp[0].low(cN, polar(rng)); r += h * hLp[1].low(cN, polar(rng));
            }
            if (s.drive > 0) { l = softClip(l * drv) * comp; r = softClip(r * drv) * comp; }
            if (tape) { l = wHp[0].high(cH, wLp[0].low(cL, l)); r = wHp[1].high(cH, wLp[1].low(cL, r)); }
            lowS[0] += lowC * (l - lowS[0]); lowS[1] += lowC * (r - lowS[1]);
            highS[0] += highC * (l - highS[0]); highS[1] += highC * (r - highS[1]);
            l += s.low * lowS[0] + s.high * (l - highS[0]);
            r += s.low * lowS[1] + s.high * (r - highS[1]);
            dlTime += (s.dSamples - dlTime) * 0.0005f;
            float dL = tap(dl[0], dlW, dlTime, kDl - 1), dR = tap(dl[1], dlW, dlTime, kDl - 1);
            dlLp[0] += dCoef * (dL - dlLp[0]); dlLp[1] += dCoef * (dR - dlLp[1]);
            dl[0][size_t(dlW)] = (l + r) * 0.5f * (s.dMix > 0 ? 1.0f : 0.0f) + s.dFb * dlLp[1] + 1e-20f;
            dl[1][size_t(dlW)] = s.dFb * dlLp[0] + 1e-20f;
            dlW = (dlW + 1) & (kDl - 1);
            l += s.dMix * dlLp[0]; r += s.dMix * dlLp[1];
            {
                float in[2] = {l, r};
                for (int q = 0; q < 4; q++) {
                    float d = apLen[q] * k;
                    float o = tap(ap[q], apW, d, 2047);
                    float v = in[q & 1] - 0.6f * o;
                    ap[q][size_t(apW)] = v + 1e-20f;
                    in[q & 1] = o + 0.6f * v;
                }
                rvPh += 0.31f / sr;
                if (rvPh > 1) rvPh -= 1;
                float o[8];
                for (int q = 0; q < 8; q++) {
                    float d = len[q] * scale + s.rMod * 9.0f * k * (1.0f + fastSin(rvPh + q * 0.125f));
                    float v = tap(rv[q], rvW, d, kRv - 1);
                    rvLp[q] += damp * (v - rvLp[q]);
                    o[q] = rvLp[q];
                }
                float wl = 0.5f * (o[0] - o[2] + o[4] - o[6]), wr = 0.5f * (o[1] - o[3] + o[5] - o[7]);
                for (int step = 1; step < 8; step <<= 1)
                    for (int a = 0; a < 8; a += step << 1)
                        for (int b = a; b < a + step; b++) {
                            float u = o[b], v = o[b + step];
                            o[b] = u + v; o[b + step] = u - v;
                        }
                for (int q = 0; q < 8; q++) rv[q][size_t(rvW)] = in[q & 1] * 0.5f + o[q] * 0.35355339f * fb[q] + 1e-20f;
                l += s.rMix * wl; r += s.rMix * wr;
            }
            apW = (apW + 1) & 2047;
            rvW = (rvW + 1) & (kRv - 1);
            L[i] = softClip(l * s.volume);
            R[i] = softClip(r * s.volume);
        }
        wowD = wowTo;
    }
};

} // namespace vb
