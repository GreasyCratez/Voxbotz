// Voxbotz engine. No allocation, locks, files or logging in here; buffers are members sized in the constructor.
// Original code (MIT). Control runs once a TICK (64 samples or less), audio in between.
//
//   WHO SPEAKS   one of: the robot's own words (vb_speech.h), the live track from Voxbotz Send (24 band meters, an S
//                detector and a pitch tracker), a recorded take of it, or a drum pattern. All give the same thing: a
//                Frame, 24 numbers that say how far each band is open.
//   THE MOUTH    freeze and stutter hold the frame, Patch re-wires which band opens which, Rise and Fall slow it down.
//   WHAT SINGS   the keys (12 voices, two oscillators, sub, noise, ring) and / or another track.
//   FOUR ROBOTS  all fed by one bank of 24 band-pass filters on the carrier, so four cost little more than one:
//                Vocoder (the frame opens the bands), Choir (a vowel opens them, no speech needed), Computer (the frame
//                after a slow, coarse chip) and beside the bank the Talk Box (three resonances that chase the formants).
//   then the frequency shifter and the ensemble. Phaser, drive, echo and reverb are Fx in vb_dsp.h.
#pragma once
#include "vb_speech.h"

namespace vb {

typedef float v4 __attribute__((vector_size(16)));
constexpr int NV = NB / 4;
inline v4 all4(float x) { return v4{x, x, x, x}; }
inline float sum4(v4 x) { return x[0] + x[1] + x[2] + x[3]; }

struct Bank24 {                      // two band-pass filters in a row for each of 24 bands, four bands at a time
    v4 a1[NV], b1[NV], a2[NV], b2[NV], g[NV], k[NV], d[NV];
    Bank24() { clear(); for (int i = 0; i < NV; i++) { g[i] = all4(0.1f); k[i] = all4(0.3f); d[i] = all4(1); } }
    void clear() { for (int i = 0; i < NV; i++) a1[i] = b1[i] = a2[i] = b2[i] = all4(0); }
    void tune(int b, float hz, float q, float sr) {
        const float w = std::tan(kPi * clampf(hz, 30.0f, 0.44f * sr) / sr), kk = 1.0f / q;
        g[b >> 2][b & 3] = w; k[b >> 2][b & 3] = kk; d[b >> 2][b & 3] = 1.0f / (1.0f + w * (w + kk));
    }
    inline v4 run(int i, v4 x) {
        v4 hp = (x - (g[i] + k[i]) * a1[i] - b1[i]) * d[i], v = g[i] * hp, bp = v + a1[i];
        a1[i] = v + bp; v = g[i] * bp; v4 lp = v + b1[i]; b1[i] = v + lp;
        x = bp * k[i];
        hp = (x - (g[i] + k[i]) * a2[i] - b2[i]) * d[i]; v = g[i] * hp; bp = v + a2[i];
        a2[i] = v + bp; v = g[i] * bp; lp = v + b2[i]; b2[i] = v + lp;
        return bp * k[i];
    }
};

struct Ctl {
    float sr = 44100, bpm = 120;
    int source = 0; float speed = 1, shift = 1, hiss = 0.5f, vocode = 0, choir = 0, talkbox = 0, compute = 0;
    int word[8]{}, trig = 0; float slur = 0.3f, inflect = 0, diction = 0.5f; bool rec = false; int take = 0; float tStart = 0, tLen = 1;
    float gain = 1, gate = 0, even = 0, clarity = 0.5f, follow = 0; int snap = 0, skey = 0; float accent = 0;
    bool freeze = false; int stutter = 0; float rise = 4, fall = 35; int csrc = 0; float cgain = 1, cthru = 0, vthru = 0;
    float vowel = 0.5f, csize = 1, catk = 60, crel = 500, tbite = 0.5f, tdrive = 0.3f, tmouth = 1, tube = 0.4f, crate = 22; int cbits = 3; float ccrush = 0, cbuzz = 0;
    int beat = 0; float bgate = 0, bdecay = 0.18f, bswing = 0;
    int bands = 3; float width = 0.5f, tilt = 0, spread = 0.4f; int patch = 0; float pamt = 1, stretch = 0, reso = 0;
    float mdepth = 0, mrate = 0.4f; int msync = 0, mshape = 0; float fmix = 0, fhz = 30, ffb = 0, fwide = 0;
    float lev[16]{};
    int w1 = 0, w2 = 1; float o1 = 0, o2 = 0, s1 = 0.5f, l1 = 0.8f, l2 = 0.5f, sub = 0, noise = 0, ring = 0, fat = 0, atk = 4, rel = 180, glide = 0; int kmode = 0;
    int chord = 0, chordKey = 0, voicing = 0; float strum = 0, vib = 0, vrate = 5, vdelay = 0.3f; int wheel = 0;
    float octave = 0, tune = 0, bendRange = 2, vel = 0.2f;
    EnsCtl ens;
    float cross = 0, leak = 0, howl = 0, starve = 0, xtal = 0, rot = 0; int rom = 0; bool bent = false;
};
struct Controls { float bend = 0, wheel = 0, pressure = 0; bool pedal = false; };

struct Voice {
    float p1 = 0, p2 = 0, p3 = 0, p4 = 0, ps = 0, pitch = 60, target = 60, lv = 0, aNow = 0, vel = 1, age = 0;
    int key = -1, note = -1, ch = 0, st = 0, wait = 0; bool down = false, held = false, off = false; unsigned id = 0;
    bool active() const { return st != 0 || wait > 0; }
};

// One recorded take of the live voice: frames, not sound. 27 bytes every 10 ms.
constexpr int kTakeFrames = 800, kTakeStep = kStep;
struct Take { int len = 0; uint8_t d[size_t(kTakeFrames) * kTakeStep]; };

struct Engine {
    Ctl c;
    Voice v[MAXV], ghost;                 // ghost: the note nobody plays, for Follow
    Controls ctrl[16]{};
    Speaker say;
    Ensemble ens;
    Take takes[4];
    unsigned seq = 0;
    uint32_t rng = 22222, brng = 99991;
    int keys[32]{}, keyCh[32]{}, nKeys = 0;
    long sinceNote = 1 << 30, sinceOff = 1 << 30;
    float vibPh = 0, vibVal = 0;
    FreeLfo motion;
    double beatPos = 0; long lastStut = -1, lastStep = -1;
    float vocEnv = 0, choEnv = 0;         // the two ways the sound opens and shuts with the keys

    // the ear: what the live track says
    Bank24 ear; float eEnv[NB]{}, earLv = 0, evenG = 1, gateG = 0, peakIn = 0; bool earOn = false;
    static constexpr int kPt = 1024; float pt[kPt]{}; int ptW = 0, ptN = 0; float ptA = 0, ptB = 0, ptC = 0; int ptClock = 0, ptDiv = 0; float ptAcc = 0;
    float heard = 45, clear01 = 0, meanNote = 45; bool heardAny = false;
    float weight[NB]{};

    // the frame on its way to the bands
    Frame raw, held; bool holding = false;
    float gs[NB]{}, uNow = 0, takePos = 0; bool takeRun = false;
    float drums[3] = {0, 0, 0}, chop = 1;
    int recPos = -1; float recClock = 0; bool recWas = false, recDone = false;
    int scriptIds[8] = {-1, -1, -1, -1, -1, -1, -1, -1};
    float lvNow = 0, pitNow = 0;

    // the bank on the carrier
    Bank24 syn; float sHz[NB]{}, sQ = -1, sShift = -1, sStretch = -9, qGain = 1;
    v4 gL[NV], gR[NV], gC[NV];
    float qFrame[NB]{}, qClock = 1; float hz[NB], lhz[NB];
    float crHold = 0, crAcc = 1, cBase = 0;
    // talk box
    Coef tc[3], tLow, tBody; Svf tf[3], tl, tb; float tF[3] = {500, 1400, 2500}, tG[3] = {0, 0, 0}, dcT = 0;
    // shifter
    float hA[4][2]{}, hB[4][2]{}, hz1 = 0, fPh = 0; std::vector<float> fbuf; int fW = 0;
    // bends
    float fbL = 0, sag = 0, stuck[NB]{}; std::vector<float> howlBuf; int hW = 0; float xPh = 0, drop = 1, howlDc = 0;
    // smoothed levels
    float mVoc = 0, mCho = 0, mTalk = 0, mComp = 0, mThru = 0, mVthru = 0;
    float bars[16]{};

    Engine() : fbuf(8192, 0.0f), howlBuf(4096, 0.0f) {
        for (int k = 0; k < NB; k++) { hz[k] = bandHz(float(k)); lhz[k] = std::log2(hz[k]); }
        for (int i = 0; i < NV; i++) gL[i] = gR[i] = gC[i] = all4(0);
    }
    void clear() {
        for (auto& x : v) x = Voice{};
        ghost = Voice{};
        for (auto& k : ctrl) k = Controls{};
        say.clear(); ens.clear(); ear.clear(); syn.clear();
        nKeys = 0; seq = 0; sinceNote = sinceOff = 1 << 30; vocEnv = choEnv = 0;
        for (int k = 0; k < NB; k++) { eEnv[k] = gs[k] = qFrame[k] = stuck[k] = 0; }
        for (int i = 0; i < NV; i++) gL[i] = gR[i] = gC[i] = all4(0);
        for (float& x : pt) x = 0;
        for (auto& x : hA) x[0] = x[1] = 0;
        for (auto& x : hB) x[0] = x[1] = 0;
        for (auto& x : hAy) x[0] = x[1] = 0;
        for (auto& x : hBy) x[0] = x[1] = 0;
        shNow = talkNow = lastNote = 0;
        std::fill(fbuf.begin(), fbuf.end(), 0.0f); std::fill(howlBuf.begin(), howlBuf.end(), 0.0f);
        for (auto& f : tf) f = Svf{};
        tl = tb = Svf{};
        raw = held = Frame{}; holding = false; earLv = 0; evenG = 1; gateG = 0; uNow = 0; takeRun = false; takePos = 0;
        drums[0] = drums[1] = drums[2] = 0; chop = 1; recPos = -1; recWas = false; lastStut = lastStep = -1; beatPos = 0;
        clear01 = 0; heardAny = false; sQ = -1; sag = 0; drop = 1; hz1 = 0; fPh = 0; crHold = 0; crAcc = 1; cBase = 0; dcT = 0; howlDc = 0; qClock = 1;
        mVoc = c.vocode; mCho = c.choir; mTalk = c.talkbox; mComp = c.compute; mThru = c.cthru; mVthru = c.vthru; lvNow = pitNow = 0; peakIn = 0;
    }

    // ---- notes -----------------------------------------------------------------------------------------------------
    static int chordTones(const Ctl& c, int key, int* out) {
        static const int shapes[13][6] = {{1, 0}, {2, 0, 12}, {3, 0, 7, 12}, {4, 0, 4, 7, 12}, {4, 0, 3, 7, 12}, {4, 0, 4, 7, 11}, {4, 0, 3, 7, 10},
            {5, 0, 4, 7, 10, 14}, {5, 0, 4, 7, 11, 14}, {5, 0, 3, 7, 10, 14}, {5, 0, 3, 10, 14, 17}, {5, 0, 4, 7, 9, 14}, {5, 0, 5, 10, 14, 21}};
        int n = 0;
        if (c.chord < 13) { n = shapes[c.chord][0]; for (int i = 0; i < n; i++) out[i] = key + shapes[c.chord][i + 1]; }
        else {
            static const int scales[2][7] = {{0, 2, 4, 5, 7, 9, 11}, {0, 2, 3, 5, 7, 8, 10}};
            const int* s = scales[c.chordKey & 1];
            int rel = key - c.chordKey / 2, oct = int(std::floor(rel / 12.0f)), pc = rel - 12 * oct, deg = 0;
            for (int i = 0; i < 7; i++) if (s[i] <= pc) deg = i;
            n = c.chord == 13 ? 4 : 5;
            for (int i = 0; i < n; i++) { int d = deg + 2 * i; out[i] = c.chordKey / 2 + 12 * (oct + d / 7) + s[d % 7]; }
        }
        if (n >= 3) {
            if (c.voicing == 1) out[1] += 12;
            if (c.voicing == 2) out[n - 2] -= 12;
            if (c.voicing == 3) { out[1] += 12; if (n > 3) out[3] += 12; }
        }
        return n;
    }
    int who() const {                     // 1 words, 2 live, 3 take, 4 beat
        if (c.source == 0) return earOn ? 2 : 1;
        return c.source;
    }
    void spell() {                        // the word knobs, before the block's notes are played
        bool turned = false;
        for (int i = 0; i < 8; i++) if (c.word[i] != scriptIds[i]) { scriptIds[i] = c.word[i]; turned = true; }
        if (turned) { say.script.build(c.word); say.rebuilt(); }
    }
    void speakNow() {
        const int w = who();
        if (w == 1) {
            if (c.trig == 0) say.startWord(say.nextWord);
            else if (c.trig == 1 || !say.running || nKeys <= 1) { if (c.trig != 3 || !say.running) say.startWord(0); }
        }
        if (w == 3 && (c.trig < 2 || !takeRun || (c.trig == 2 && nKeys <= 1))) { takePos = 0; takeRun = true; }
    }
    void startVoice(int key, int note, int ch, int vel, int wait) {
        Voice* best = nullptr;
        for (auto& x : v) if (x.active() && x.note == note && x.ch == ch) { best = &x; break; }
        if (!best && c.kmode == 1) best = &v[0];
        if (!best) for (auto& x : v) if (!x.active()) { best = &x; break; }
        if (!best) { float q = 1e9f; for (auto& x : v) { const float s = (x.down ? 10.0f : 0.0f) + x.lv - 1e-6f * float(seq - x.id); if (s < q) { q = s; best = &x; } } }
        Voice& x = *best;
        const bool was = x.active();
        float from = float(note);
        if (c.glide > 0.5f && lastNote > 0) from = was && c.kmode == 1 ? x.pitch : lastNote;
        if (!was) { x.p1 = hash01(); x.p2 = hash01(); x.p3 = hash01(); x.p4 = hash01(); x.ps = 0; x.lv = 0; x.aNow = 0; }
        if (!(was && c.kmode == 1 && c.glide <= 0.5f)) x.pitch = from;
        x.target = float(note); if (c.glide <= 0.5f) x.pitch = float(note);
        x.key = key; x.note = note; x.ch = ch; x.down = true; x.held = x.off = false; x.id = ++seq; x.age = 0;
        x.vel = 1 - c.vel * (1 - vel / 127.0f); x.wait = wait; x.st = wait ? 0 : 1;
        lastNote = float(note);
    }
    float lastNote = 0;
    float hash01() { rng = rng * 1664525u + 1013904223u; return float(rng >> 8) / 16777216.0f; }
    void removeKey(int i) { for (nKeys--; i < nKeys; i++) { keys[i] = keys[i + 1]; keyCh[i] = keyCh[i + 1]; } }
    void noteOn(int ch, int n, int vel) {
        if (c.kmode == 2 && nKeys == 0) for (auto& x : v) if (x.active()) { x.down = false; x.off = true; }          // Drone: the new chord ends the old
        for (int i = 0; i < nKeys; i++) if (keys[i] == n && keyCh[i] == ch) { removeKey(i); break; }
        if (nKeys < 32) { keys[nKeys] = n; keyCh[nKeys++] = ch; }
        if (sinceNote > long(0.045f * c.sr)) speakNow();             // the keys of one chord say one word
        sinceNote = 0;
        int tone[6], count = c.kmode == 1 ? 1 : chordTones(c, n, tone);
        if (c.kmode == 1) tone[0] = n;
        std::sort(tone, tone + count);
        for (int i = 0; i < count; i++)
            if (tone[i] >= 0 && tone[i] <= 127) startVoice(n, tone[i], ch, vel, int(c.strum * i / std::max(1, count - 1)));
    }
    void noteOff(int ch, int n) {
        for (int i = 0; i < nKeys; i++) if (keys[i] == n && keyCh[i] == ch) { removeKey(i); break; }
        sinceOff = 0;
        if (c.kmode == 2) return;
        if (c.kmode == 1) {
            if (nKeys > 0) { v[0].target = float(keys[nKeys - 1]); v[0].key = v[0].note = keys[nKeys - 1]; lastNote = v[0].target; if (c.glide <= 0.5f) v[0].pitch = v[0].target; return; }
        }
        for (auto& x : v) if (x.active() && x.down && x.key == n && x.ch == ch) { x.down = false; if (ctrl[ch].pedal) x.held = true; else x.off = true; }
    }
    void pedalUp(int ch) { for (auto& x : v) if (x.held && x.ch == ch) { x.held = false; x.off = true; } }
    void allOff(int ch, bool now) {
        for (int i = nKeys - 1; i >= 0; i--) if (keyCh[i] == ch) removeKey(i);
        for (auto& x : v) if (x.active() && x.ch == ch) { if (now) x = Voice{}; else { x.down = x.held = false; x.off = true; } }
        if (now) { vocEnv = 0; choEnv = 0; say.running = false; }
    }

    // ---- the ear ---------------------------------------------------------------------------------------------------
    void listen(const float* mic, int n, Frame& f) {
        if (tunedSr != c.sr) { tunedSr = c.sr; for (int k = 0; k < NB; k++) ear.tune(k, hz[k], 5.0f, c.sr); }
        float pk = 0; for (int i = 0; i < n; i++) pk = std::max(pk, std::fabs(mic[i]));
        const float dt = n / c.sr;
        peakIn += (pk > peakIn ? 1.0f : 1 - std::exp(-dt / 0.15f)) * (pk - peakIn);
        const float thr = 0.0006f * std::exp2(c.gate * 8.0f), want = c.gate <= 0 || peakIn > thr ? 1.0f : 0.0f;
        gateG += (1 - std::exp(-dt / (want > gateG ? 0.002f : 0.06f))) * (want - gateG);
        if (peakIn > std::max(thr, 0.0006f)) {
            const float to = std::pow(0.35f / std::max(0.004f, peakIn), 0.95f * c.even);
            evenG += (1 - std::exp(-dt / (to < evenG ? 0.01f : 0.45f))) * (to - evenG);
        }
        const float g = clampf(evenG, 0.05f, 40.0f) * gateG;
        const v4 up = all4(1 - std::exp(-1.0f / (0.0015f * c.sr))), dn = all4(1 - std::exp(-1.0f / (0.008f * c.sr)));
        v4 e[NV]; std::memcpy(e, eEnv, sizeof(e));
        for (int i = 0; i < n; i++) {
            const v4 x = all4(clampf(mic[i] * g, -4.0f, 4.0f) + 1e-18f);
            for (int j = 0; j < NV; j++) {
                v4 y = ear.run(j, x);
                y = (v4)((__typeof__(y < y))y & (y > -y)) - (v4)((__typeof__(y < y))y & (y <= -y));      // |y|
                const __typeof__(y < y) m = y > e[j];
                const v4 k = (v4)(((__typeof__(m))up & m) | ((__typeof__(m))dn & ~m));
                e[j] += k * (y - e[j]);
            }
            pitchIn(mic[i]);
        }
        std::memcpy(eEnv, e, sizeof(e));
        float all = 1e-6f, top = 0, lv = 0;
        const float tiltUp = 0.10f + 0.60f * c.clarity;
        for (int k = 0; k < NB; k++) {
            const float y = eEnv[k];
            all += y; if (k >= NB - 5) top += y;
            lv += y * y;
        }
        // sharpen: a band gives way to a louder neighbour, and peaks stand out a little more than they came in
        for (int k = 0; k < NB; k++) {
            const float a = k ? eEnv[k - 1] : 0.0f, b = k + 1 < NB ? eEnv[k + 1] : 0.0f;
            const float y = 30.0f * std::max(0.25f * eEnv[k], eEnv[k] - 0.22f * (a + b)) * std::exp2(tiltUp * (lhz[k] - 9.2f));
            f.g[k] = y * std::sqrt(std::sqrt(std::min(4.0f, 0.6f * y)));
        }
        const float ratio = (top / 5) / (all / NB);
        f.u = sat((ratio - 0.8f) * 1.4f);
        f.level = sat(3.0f * std::sqrt(lv)); f.voiced = f.level * (1 - f.u);
        f.note = heard; f.pitch = clampf(heard - meanNote, -12.0f, 12.0f) * clear01;
        f.a = 1.4f * f.level; peaks(f);
    }
    float tunedSr = 0;
    void pitchIn(float x) {                          // every fourth sample of a dull copy
        ptA += 0.16f * (x - ptA); ptB += 0.16f * (ptA - ptB); ptC += 0.004f * (ptB - ptC);
        if (++ptDiv < 4) return;
        ptDiv = 0; pt[ptW] = ptB - ptC; ptW = (ptW + 1) & (kPt - 1);
    }
    void track(float dt) {                           // once every 10 ms: normalised autocorrelation, 65 to 520 Hz
        const float r = c.sr * 0.25f;
        const int lo = std::max(8, int(r / 520.0f)), W = std::min(384, int(r * 0.030f)), hi = std::min(int(r / 65.0f), kPt - W - 4);
        float b[kPt];
        const int N = W + hi + 2, s = (ptW - N) & (kPt - 1);
        for (int i = 0; i < N; i++) b[i] = pt[(s + i) & (kPt - 1)];
        float e0 = 1e-9f, e1 = 0;
        for (int i = 0; i < W; i++) e0 += b[i] * b[i];
        for (int i = lo; i < lo + W; i++) e1 += b[i] * b[i];
        float nac[kPt / 2 + 2], best = 0; int top = 0;
        for (int L = lo; L <= hi && L < kPt / 2; L++) {
            v4 q = all4(0);
            for (int i = 0; i + 3 < W; i += 4) { v4 x, y; std::memcpy(&x, b + i, 16); std::memcpy(&y, b + i + L, 16); q += x * y; }
            nac[L] = 2 * sum4(q) / (e0 + e1 + 1e-9f);
            if (nac[L] > best) { best = nac[L]; top = L; }
            e1 += b[L + W] * b[L + W] - b[L] * b[L];
        }
        const bool sure = best > 0.72f && e0 > 1e-5f * W * 0.01f;
        if (sure) {
            for (int L = lo + 1; L < top; L++) if (nac[L] > 0.88f * best && nac[L] >= nac[L - 1] && nac[L] >= nac[L + 1]) { top = L; break; }      // the shortest good period
            float d = 0;
            if (top > lo && top < hi && top + 1 < kPt / 2) { const float a = nac[top - 1], m = nac[top], z = nac[top + 1], q = a - 2 * m + z; if (q < -1e-6f) d = clampf(0.5f * (a - z) / q, -0.5f, 0.5f); }
            const float note = 69 + 12 * std::log2(r / (top + d) / 440.0f);
            heard = heardAny && std::fabs(note - heard) < 5 ? heard + 0.6f * (note - heard) : note;
            meanNote = heardAny ? meanNote + (1 - std::exp(-dt / 1.5f)) * (heard - meanNote) : heard;
            heardAny = true;
        }
        clear01 += (1 - std::exp(-dt / 0.02f)) * ((sure ? 1.0f : 0.0f) - clear01);
    }
    void peaks(Frame& f) const {                     // where the energy sits in the three formant regions
        static const float lo[3] = {220, 850, 1900}, hi[3] = {900, 2300, 3700};
        for (int i = 0; i < 3; i++) {
            float s = 1e-6f, m = 0;
            for (int k = 0; k < NB; k++) if (hz[k] >= lo[i] && hz[k] <= hi[i]) { float w = f.g[k]; w *= w; w *= w; s += w; m += w * lhz[k]; }
            f.f[i] = s > 2e-6f ? std::exp2(m / s) : 0.5f * (lo[i] + hi[i]);
        }
    }

    // ---- takes ------------------------------------------------------------------------------------------------------
    void record(const Frame& f, float dt) {
        recDone = false;
        if (c.rec && !recWas) { recPos = 0; recClock = 0; }
        if (!c.rec) recPos = -1;
        recWas = c.rec;
        if (recPos < 0 || !earOn) return;
        Take& t = takes[c.take];
        if (recPos == 0 && f.level < 0.08f) return;                       // waits for the first sound
        if (recPos == 0) t.len = 0;
        recClock += dt;
        if (recPos > 0 && recClock < 0.01f) return;
        recClock = recPos ? recClock - 0.01f : 0;
        uint8_t* d = t.d + size_t(recPos) * kTakeStep;
        for (int k = 0; k < NB; k++) d[k] = pack(f.g[k]);
        d[NB] = uint8_t(255 * sat(f.u)); d[NB + 1] = uint8_t(clampf(f.pitch * 8 + 128.5f, 0.0f, 255.0f)); d[NB + 2] = uint8_t(255 * sat(f.level));
        t.len = ++recPos;
        if (recPos >= kTakeFrames) { recPos = -1; recDone = true; }
    }
    void playTake(float dt, float rate, Frame& f) {
        const Take& t = takes[c.take];
        const int a = int(c.tStart * float(std::max(0, t.len - 2))), len = std::max(2, int(c.tLen * float(t.len - a)));
        if (t.len < 4) { f = Frame{}; takeRun = false; return; }
        if (c.trig == 3) takeRun = true;
        if (!takeRun) { f = Frame{}; return; }
        takePos += dt * 100.0f * rate;
        if (takePos >= float(len - 1)) { if (c.trig >= 2) takePos = std::fmod(takePos, float(len - 1)); else { takeRun = false; f = Frame{}; return; } }
        const int i = std::min(t.len - 2, a + int(takePos)); const float q = takePos - std::floor(takePos);
        const uint8_t *x = t.d + size_t(i) * kTakeStep, *y = x + kTakeStep;
        unpackFrame(x, y, q, f); peaks(f);
    }

    // ---- the drum machine: kick opens the low bands, snare the middle, hat the top -----------------------------------------
    void drum(float dt) {
        static const char* const pat[8][3] = {
            {"x...x...x...x...", "....x.......x...", "..x...x...x...x."}, {"x.......x.x.....", "....x.......x...", "x.x.x.x.x.x.x.x."},
            {"x..x..x...x.....", "....x.......x..x", "x.xxx.xxx.xxx.xx"}, {"x..x......x..x..", "....x..x.x..x...", "x.x.x.x.x.x.x.xx"},
            {"x.........x.....", "........x.......", "x...x...x...x.x."}, {"x......x..x.....", "........x.......", "x.xxx.x.xxxxx.x."},
            {"x..x..x.x..x..x.", "......x.......x.", "xxxxxxxxxxxxxxxx"}, {"x...............", "........x.......", "xxxxxxxxxxxxxxxx"}};
        const double pos = beatPos * 4;
        long step = long(std::floor(pos));
        if ((step & 1) && pos - double(step) < 0.66 * c.bswing) --step;              // swing: the odd sixteenth comes late
        if (step != lastStep) {
            lastStep = step;
            const int i = int(((step % 16) + 16) % 16);
            for (int d = 0; d < 3; d++) if (pat[c.beat][d][i] == 'x') drums[d] = d == 2 && (i & 1) ? 0.6f : 1.0f;
        }
        const float q[3] = {1.0f, 0.8f, 0.4f};
        for (int d = 0; d < 3; d++) drums[d] *= std::exp(-dt / (c.bdecay * q[d]));
        chop = sat(1.5f * std::max(drums[0], std::max(drums[1], 0.7f * drums[2])));
    }
    void drumFrame(Frame& f) const {
        const float a = drums[0] * drums[0], b = drums[1] * drums[1], h = drums[2] * drums[2];
        for (int k = 0; k < NB; k++) {
            const float x = lhz[k];
            const float lo = 1 / (1 + std::exp((x - 7.9f) * 4)), mid = std::exp(-(x - 10.3f) * (x - 10.3f) * 0.55f), top = 1 / (1 + std::exp((12.2f - x) * 4));
            f.g[k] = 3.2f * a * lo + 2.4f * b * mid + 3.0f * h * top;
        }
        const float s = a + b + h;
        f.u = s > 1e-3f ? (0.55f * b + 0.9f * h) / s : 0; f.level = f.voiced = sat(s); f.pitch = 0; f.note = 45; f.a = sat(a + b); peaks(f);
    }

    static float snapNote(float n, int mode, int key) {
        if (mode == 0) return n;
        static const int scales[3][12] = {{0, 0, 2, 2, 4, 5, 5, 7, 7, 9, 9, 11}, {0, 0, 2, 3, 3, 5, 5, 7, 8, 8, 10, 10}, {0, 0, 3, 3, 3, 5, 5, 7, 7, 10, 10, 10}};
        const int r = int(std::floor(n + 0.5f));
        if (mode == 1) return float(r);
        const int pc = (((r - key) % 12) + 12) % 12;
        return float(r - pc + scales[mode - 2][pc]);
    }

    // ---- one tick -----------------------------------------------------------------------------------------------------
    void process(const float* mic, const float* trackIn, float* L, float* R, int n) {
        const float dt = n / c.sr;
        const float ctl = 1 - std::exp(-dt / 0.012f);
        mVoc += ctl * (c.vocode - mVoc); mCho += ctl * (c.choir - mCho); mTalk += ctl * (c.talkbox - mTalk); mComp += ctl * (c.compute - mComp);
        mThru += ctl * (c.cthru - mThru); mVthru += ctl * (c.vthru - mVthru);
        sinceNote = std::min(sinceNote + n, 1L << 30); sinceOff = std::min(sinceOff + n, 1L << 30);
        const bool bent = c.bent;
        const float xtal = bent ? c.xtal : 0, starve = bent ? c.starve : 0, howl = bent ? c.howl : 0, leak = bent ? c.leak : 0, cross = bent ? c.cross : 0, rot = bent ? c.rot : 0;
        const int rom = bent ? c.rom : 0;
        float wheel = 0, bendMax = 0;
        for (auto& k : ctrl) { wheel = std::max(wheel, k.wheel); if (std::fabs(k.bend) > std::fabs(bendMax)) bendMax = k.bend; }

        // who speaks
        const int w = who();
        if (c.trig == 3 && w == 1 && !say.running) say.startWord(0);
        const bool anyDown = nKeys > 0 || c.kmode == 2, keysOn = anyDown || anyHeld();
        float rate = c.speed;
        float wob = 0;
        if (xtal > 0) { xPh += dt * (0.7f + 5 * xtal); xPh -= std::floor(xPh); wob = fastSin(xPh) * 0.12f * xtal; rate *= std::exp2(-1.6f * xtal + 2 * wob); }
        Frame live;
        const bool wantEar = earOn || howl > 0;
        if (wantEar) {
            float x[TICK];
            const float hg = howl * 1.6f;
            for (int i = 0; i < n; i++) {
                x[i] = mic[i] * c.gain;
                if (howl > 0) { const float y = howlBuf[size_t((hW + i - int(0.014f * c.sr)) & 4095)]; x[i] += hg * y; }
            }
            listen(x, n, live);
            ptClock += n;
            if (ptClock >= int(0.01f * c.sr)) { ptClock = 0; if (c.follow > 0 || c.rec || c.inflect > 0) track(0.01f); }
        } else { clear01 = 0; peakIn = 0; }
        record(live, dt);
        drum(dt);
        if (w == 1) say.step(dt, c.trig, keysOn && c.kmode != 2, rate, c.slur, c.diction, rot, rom, raw), peaks(raw);
        else if (w == 2) {
            if (rot > 0) {                              // the live voice over the bent chip: bands read from the wrong place
                const uint32_t h = hash32(uint32_t(beatPos * 8) * 77777u + 13u);
                if (float(h >> 20) / 4096.0f < rot) { Frame y = live; const int xo = int(h & 7) + 1; for (int k = 0; k < NB; k++) live.g[k] = y.g[(k ^ xo) % NB]; }
            }
            raw = live;
        }
        else if (w == 3) playTake(dt, rate, raw);
        else drumFrame(raw);
        if (howl > 0 && w != 2) for (int k = 0; k < NB; k++) raw.g[k] += std::min(3.0f, 0.8f * howl * live.g[k]);

        // freeze and stutter
        int st = c.stutter;
        if (c.wheel == 2 && wheel > 0.03f) st = 1 + std::min(6, int(wheel * 7));
        static const float div[] = {0, 2, 1, 0.5f, 1.0f / 3, 0.25f, 1.0f / 6, 0.125f};
        if (st) {
            const long at = long(std::floor(beatPos / div[st] + 1e-6));
            if (at != lastStut) { lastStut = at; held = raw; }
            raw = held;
        } else lastStut = -1;
        if (c.freeze) { if (!holding) { held = raw; holding = true; } raw = held; } else holding = false;

        // which band opens which
        float g[NB];
        for (int k = 0; k < NB; k++) {
            int from = k;
            switch (c.patch) {
            case 1: from = NB - 1 - k; break;
            case 2: from = k ^ 1; break;
            case 3: from = (k + NB / 2) % NB; break;
            case 4: from = (k & 1) ? k : -1; break;
            case 5: { static const int8_t s[NB] = {5, 14, 2, 9, 19, 0, 12, 7, 16, 3, 21, 10, 1, 18, 6, 13, 23, 8, 4, 20, 11, 22, 15, 17}; from = s[k]; break; }
            default: break;
            }
            g[k] = c.patch == 0 ? raw.g[k] : lerp(raw.g[k], from < 0 ? 0.0f : raw.g[from], c.pamt);
        }
        if (cross > 0) {
            static const int8_t lead[12][2] = {{3, 17}, {8, 12}, {1, 21}, {6, 15}, {10, 19}, {0, 9}, {4, 23}, {13, 5}, {7, 20}, {2, 11}, {14, 22}, {16, 18}};
            const float many = cross * 12;
            for (int i = 0; i < 12; i++) { const float m = sat(many - i); if (m <= 0) break; const int a = lead[i][0], b = lead[i][1]; const float x = g[a], y = g[b]; g[a] = lerp(x, y, m); g[b] = lerp(y, x, m); }
        }
        static const int group[] = {3, 2, 0, 1};        // 8, 12, 16, 24 bands
        if (c.bands == 2) for (int k = 0; k + 2 < NB; k += 3) { const float a = 0.67f * g[k] + 0.33f * g[k + 1], b = 0.33f * g[k + 1] + 0.67f * g[k + 2]; g[k] = a; g[k + 1] = 0.5f * (a + b); g[k + 2] = b; }
        else if (group[c.bands] > 1) for (int s = group[c.bands], k = 0; k < NB; k += s) { float m = 0; for (int j = 0; j < s; j++) m += g[k + j]; for (int j = 0; j < s; j++) g[k + j] = m / s; }
        // Rise, Fall, and the capacitors that no longer let go
        const float kr = 1 - std::exp(-dt / (0.001f * c.rise)), kfl = 1 - std::exp(-dt / (0.001f * c.fall));
        const float gated = lerp(1.0f, chop, w == 4 ? 0.0f : c.bgate);
        for (int k = 0; k < NB; k++) {
            float to = clampf(g[k] * gated, 0.0f, 12.0f);
            if (leak > 0) {
                const float slow = std::exp(-dt / (0.05f * std::exp2(9.0f * leak * (0.6f + 0.4f * float((k * 7) % 5) / 4))));
                stuck[k] = std::max(to, stuck[k] * slow); to = std::max(to, stuck[k] * std::min(0.8f, 1.2f * leak));
            } else stuck[k] = 0;
            gs[k] += (to > gs[k] ? kr : kfl) * (to - gs[k]);
        }
        const float uTo = raw.u;
        uNow += (1 - std::exp(-dt / 0.003f)) * (uTo - uNow);
        lvNow += (1 - std::exp(-dt / 0.03f)) * (raw.level - lvNow);
        pitNow += (1 - std::exp(-dt / 0.02f)) * (raw.pitch - pitNow);

        // ---- what sings ------------------------------------------------------------------------------------------------
        if (starve > 0) { sag += (1 - std::exp(-dt / 0.12f)) * (std::min(1.0f, 2.2f * lvNow * (keysOn ? 1.0f : 0.0f)) - sag); if (sag > 0.55f && polar(brng) > 1 - 0.05f * starve) drop = 0.15f; } else sag = 0;
        drop += (1 - std::exp(-dt / 0.03f)) * (1 - drop);
        float car[TICK], hss[TICK];
        carrier(car, n, dt, wheel, bendMax, starve, keysOn, w);
        const float toVoc = keysOn || c.csrc || ghost.st == 1 ? 1.0f : 0.0f;
        const bool hang = hanging(w);
        vocEnv += (1 - std::exp(-dt / (0.001f * (toVoc > vocEnv ? std::max(1.5f, 0.5f * c.atk) : hang ? 60000.0f : 0.5f * c.rel)))) * (toVoc - vocEnv);
        choEnv += (1 - std::exp(-dt / (0.001f * 0.4f * (toVoc > choEnv ? c.catk : c.crel)))) * (toVoc - choEnv);
        float carDry[TICK];
        const float keysG = c.csrc == 1 ? 0.0f : 1.0f, trG = c.csrc == 0 ? 0.0f : 1.6f * c.cgain;
        const float uMix = uNow * sat(2 * c.hiss), carM = 1 - 0.92f * uMix, nzM = uMix * 1.35f * std::max(1.0f, 2 * c.hiss) * std::min(1.0f, vocEnv * 1.2f);
        for (int i = 0; i < n; i++) {
            carDry[i] = keysG * car[i] + trG * trackIn[i];
            hss[i] = polar(rng);
            car[i] = carM * carDry[i] + nzM * 0.5f * hss[i] + 1e-18f;
        }

        // ---- the bank ----------------------------------------------------------------------------------------------------
        const float ml = motion.step((c.msync ? c.bpm / (60.0f * syncBeats(c.msync)) : c.mrate) * dt, c.mshape);
        float sh = c.shift * std::exp2(c.mdepth * ml + (c.wheel == 1 ? wheel : 0.0f));
        if (xtal > 0) sh *= std::exp2(-0.9f * xtal + wob);
        const float Q = clampf(7.5f * std::exp2((0.5f - c.width) * 3.6f + 3.2f * c.reso), 0.7f, 60.0f);
        if (std::fabs(sh - sShift) > 1e-4f * sh || Q != sQ || c.stretch != sStretch) {
            sShift = sh; sQ = Q; sStretch = c.stretch; qGain = std::sqrt(Q / 3.6f) * (Q < 7.5f ? std::sqrt(Q / 7.5f) : 1.0f);
            for (int k = 0; k < NB; k++) syn.tune(k, std::exp2(9.97f + (lhz[k] - 9.97f) * (1 + 0.7f * c.stretch)) * sh, Q, c.sr);
        }
        // the computer: a slow clock and few bits
        qClock += c.crate * dt * (1 - 0.6f * xtal);
        if (qClock >= 1) {
            qClock -= std::floor(qClock);
            const float stepDb = 42.0f / float((1 << c.cbits) - 1);
            for (int k = 0; k < NB; k++) { const float db = 6.0206f * std::log2(gs[k] + 1e-6f) + 30; qFrame[k] = db <= 0.5f * stepDb ? 0.0f : std::exp2((std::floor(db / stepDb + 0.5f) * stepDb - 30) / 6.0206f); }
        }
        // the choir: one vowel, sung by whoever holds a key
        float cf[4];
        if (c.vowel != chV || c.csize != chS) {         // every vowel equally loud
            chV = c.vowel; chS = c.csize; vowelShape(chV, chS, cf);
            float e = 1e-9f;
            for (int k = 0; k < NB; k++) { chShape[k] = mouthGain(hz[k], cf, 1.0f) * std::exp2(0.7f * (lhz[k] - 9.0f)); e += chShape[k] * chShape[k]; }
            for (float& x : chShape) x *= 1 / std::sqrt(e);
        }
        for (int k = 0; k < NB; k += 1) {
            const float eq = 5.0f * bandLevel(k) * qGain * std::exp2(1.2f * c.tilt * (lhz[k] - 9.97f) + 1.1f * cross + 0.7f * xtal) * drop;
            const float ch = mCho > 1e-4f ? 1.25f * mCho * choEnv * chShape[k] * (1 - 0.75f * uMix) : 0.0f;
            const float vo = 1.0f * mVoc * vocEnv * gs[k], pan = ((k & 1) ? 1.0f : -1.0f) * c.spread;
            tgt[0][k] = eq * (vo + ch) * (1 - pan); tgt[1][k] = eq * (vo + ch) * (1 + pan); tgt[2][k] = eq * 1.3f * mComp * vocEnv * qFrame[k];
        }
        v4 dL[NV], dR[NV], dC[NV];
        const v4 inv = all4(1.0f / n);
        for (int j = 0; j < NV; j++) {
            v4 a, b, q; std::memcpy(&a, tgt[0] + 4 * j, 16); std::memcpy(&b, tgt[1] + 4 * j, 16); std::memcpy(&q, tgt[2] + 4 * j, 16);
            dL[j] = (a - gL[j]) * inv; dR[j] = (b - gR[j]) * inv; dC[j] = (q - gC[j]) * inv;
        }
        // the talk box's three resonances
        const bool talk = mTalk > 1e-4f || c.talkbox > 0;
        if (talk) {
            static const float mid[3] = {500, 1450, 2500}, gain[3] = {1.0f, 0.75f, 0.42f};
            for (int i = 0; i < 3; i++) {
                const float want = clampf(mid[i] * std::pow(std::max(80.0f, raw.f[i]) / mid[i], c.tmouth) * sh, 150.0f, 0.3f * c.sr);
                tF[i] *= std::pow(want / tF[i], 1 - std::exp(-dt / 0.008f));
                tc[i] = coef(tF[i], 3.0f * std::exp2(2.6f * c.tbite), c.sr);
                tG[i] = gain[i];
            }
            tLow = coef(9000.0f * std::exp2(-1.7f * c.tube), 0.8f, c.sr); tBody = coef(620, 1.2f, c.sr);
        }
        const float talkA0 = talkNow, talkA1 = 6.5f * mTalk * vocEnv * std::min(1.3f, raw.a * gated) * drop; talkNow = talkA1;
        const float dr = 1 + 14 * c.tdrive * c.tdrive, drC = 1 / (1 + 3.2f * c.tdrive);
        const float buzz = 1 + 10 * c.cbuzz * c.cbuzz, buC = 1 / (1 + 1.6f * c.cbuzz), hop = std::exp2(-4.2f * c.ccrush) * std::min(1.0f, 44100.0f / c.sr) * (1 - 0.5f * xtal);
        for (int i = 0; i < n; i++) {
            const v4 x = all4(car[i]);
            v4 sl = all4(0), sr = all4(0), sc = all4(0);
            for (int j = 0; j < NV; j++) {
                const v4 y = syn.run(j, x);
                gL[j] += dL[j]; gR[j] += dR[j]; gC[j] += dC[j];
                sl += y * gL[j]; sr += y * gR[j]; sc += y * gC[j];
            }
            float l = sum4(sl), r = sum4(sr), q = sum4(sc);
            crAcc += hop;
            if (crAcc >= 1) { crAcc -= 1; crHold = q; }
            q = lerp(q, crHold, std::min(1.0f, 4 * c.ccrush));
            if (c.cbuzz > 0) q = softClip(q * buzz) * buC;
            l += q; r += q;
            if (talk) {
                float z = softClip((carDry[i] + 0.05f * nzM * hss[i]) * dr * 1.5f + 0.12f * c.tdrive) * drC;
                dcT += 0.002f * (z - dcT); z -= dcT;
                float y = 0;
                for (int k = 0; k < 3; k++) y += tG[k] * tf[k].band(tc[k], z);
                y += c.tube * 0.5f * tb.band(tBody, y);
                y = tl.low(tLow, y) * lerp(talkA0, talkA1, float(i + 1) / n);
                l += y; r += y;
            }
            const float dry = mThru * carDry[i] * vocEnv;
            L[i] = l + dry; R[i] = r + dry;
        }
        if (starve > 0) { const float p = 1 + 5 * starve, q = 1 / (1 + 1.5f * starve); for (int i = 0; i < n; i++) { L[i] = softClip(L[i] * p + 0.2f * starve) * q - 0.2f * starve * q; R[i] = softClip(R[i] * p + 0.2f * starve) * q - 0.2f * starve * q; } }
        if (howl > 0) { const float q = 1 / (1 + 2.6f * howl * howl); for (int i = 0; i < n; i++) { L[i] *= q; R[i] *= q; } }
        shifter(L, R, n, c.fmix + (c.wheel == 3 ? wheel : 0.0f));
        // the loudspeaker talks into the ear
        if (howl > 0) for (int i = 0; i < n; i++) { const float y = 0.5f * (L[i] + R[i]); howlDc += 0.004f * (y - howlDc); howlBuf[size_t((hW + i) & 4095)] = 0.5f * softClip(2 * (y - howlDc)); }
        hW = (hW + n) & 4095;
        // ensemble
        float in[3][TICK];
        for (int i = 0; i < n; i++) { in[0][i] = L[i]; in[2][i] = R[i]; in[1][i] = 0.5f * (L[i] + R[i]); }
        ens.c = c.ens; ens.ensemble(in, L, R, n);
        if (mVthru > 1e-4f && earOn) for (int i = 0; i < n; i++) { const float y = mVthru * mic[i] * c.gain; L[i] += y; R[i] += y; }
        // for the picture
        const float open = std::max(vocEnv, 0.0f);
        for (int b = 0; b < 16; b++) {
            const float x = b * (NB - 1) / 15.0f; const int k = std::min(NB - 2, int(x));
            const float vo = std::max(mVoc, std::max(mTalk, mComp)) > 0.001f ? lerp(gs[k], gs[k + 1], x - k) * open : 0.0f;
            const float ch = mCho > 0.001f ? 2.2f * chShape[k] * choEnv * (anyActive() || c.csrc ? 1.0f : 0.0f) : 0.0f;
            bars[b] = std::max(vo, ch);
        }
    }
    float tgt[3][NB]{}, talkNow = 0;
    bool anyHeld() const { for (auto& x : v) if (x.active() && (x.down || x.held)) return true; return false; }
    bool anyActive() const { for (auto& x : v) if (x.active()) return true; return ghost.active(); }
    bool hanging(int w) const { return c.trig == 0 && ((w == 1 && say.busy()) || (w == 3 && takeRun)) && sinceOff < long(1.2f * c.sr); }      // a short tap still says the whole word
    static float syncBeats(int s) { static const float b[] = {1, 16, 8, 4, 2, 1, 0.5f, 0.25f}; return b[s]; }
    float bandLevel(int k) const { const float x = k * 15.0f / (NB - 1); const int i = std::min(14, int(x)); return lerp(c.lev[i], c.lev[i + 1], x - i); }
    static void vowelShape(float v, float size, float* f) {
        static const float t[5][3] = {{320, 800, 2300}, {500, 860, 2450}, {760, 1200, 2550}, {560, 1850, 2550}, {300, 2250, 3000}};       // Oo Oh Ah Eh Ee
        const float x = clampf(v, 0.0f, 1.0f) * 4; const int i = std::min(3, int(x));
        for (int k = 0; k < 3; k++) f[k] = t[i][k] * std::pow(t[i + 1][k] / t[i][k], x - i) * size;
        f[3] = 3500;
    }

    // ---- the synth: keys, chords, and the ghost that follows the voice -------------------------------------------------------
    void carrier(float* out, int n, float dt, float wheel, float bendIn, float starve, bool keysOn, int w) {
        const Tables& T = tables();
        for (int i = 0; i < n; i++) out[i] = 0;
        vibPh += c.vrate * dt; vibPh -= std::floor(vibPh); vibVal = fastSin(vibPh);
        const float vibD = 0.6f * (c.vib + (c.wheel == 0 ? wheel : 0.0f));
        const float tune = c.tune + 12 * c.octave + bendIn * c.bendRange + 0.8f * c.inflect * pitNow + 3 * c.accent * lvNow - 4 * starve * sag;
        const float follow = c.follow;
        // no key down: the ghost sings the voice's own tune
        const bool wantGhost = follow > 0 && !keysOn && lvNow > 0.03f && c.csrc != 1 && (w != 2 || clear01 > 0.05f || ghost.st);
        if (wantGhost && ghost.st != 1) { if (!ghost.st) ghost.pitch = raw.note; ghost.st = 1; ghost.vel = 1; }
        if (!wantGhost && ghost.st == 1) ghost.st = 3;
        const float gTo = w == 2 ? heard : raw.note;
        ghost.target = snapNote(gTo, c.snap, c.skey);
        const float relMs = c.choir > 0 ? std::max(c.rel, c.crel) : c.rel;
        const float up = 1 - std::exp(-dt / (0.001f * 0.35f * c.atk)), dn = 1 - std::exp(-dt / (0.001f * 0.35f * relMs)), gl = c.glide > 0.5f ? 1 - std::exp(-dt / (0.001f * 0.35f * c.glide)) : 1.0f;
        const bool hang = hanging(w);
        for (int vi = 0; vi <= MAXV; vi++) {
            Voice& x = vi == MAXV ? ghost : v[vi];
            const bool gh = vi == MAXV;
            if (x.wait > 0) { x.wait -= n; if (x.wait > 0) { if (x.off) x = Voice{}; continue; } x.wait = 0; x.st = 1; }
            if (!x.st) continue;
            if (x.off && !hang) { x.st = 3; x.off = false; }
            x.lv += (x.st == 3 ? dn : up) * ((x.st == 3 ? 0.0f : 1.0f) - x.lv);
            x.age += dt;
            if (x.st == 3 && x.lv < 4e-4f) { x.st = 0; x.lv = 0; }
            x.pitch += (gh ? 1 - std::exp(-dt / 0.02f) : gl) * (x.target - x.pitch);
            float p = x.pitch + tune + vibD * vibVal * sat((x.age - c.vdelay) * 4 + (c.wheel == 0 ? wheel * 4 : 0.0f));
            if (!gh) p += follow * (w == 2 ? clampf(heard - meanNote, -12.0f, 12.0f) * clear01 : pitNow);
            else p -= 0.8f * c.inflect * pitNow;
            const float base = 440.0f * std::exp2((clampf(p, 0.0f, 132.0f) - 69) / 12) / c.sr;
            const float aTo = x.lv * x.vel * 0.42f * (gh ? std::min(1.0f, 1.5f * follow) : 1.0f), da = (aTo - x.aNow) / n;
            const float i1 = std::min(0.45f, base * std::exp2(c.o1)), i2 = std::min(0.45f, base * std::exp2(c.o2));
            const float det = 0.010f * c.fat * c.fat + 0.004f * c.fat, f1 = i1 * (1 + det), f2 = i2 * (1 - 1.13f * det);
            Osc A = osc(T, c.w1, c.s1, i1), B = osc(T, c.w2, 0.5f, i2);
            const float fg = 0.8f * std::min(1.0f, c.fat * 4), norm = 1 / std::sqrt(1 + 0.6f * fg * fg);
            const float subI = 0.5f * std::min(i1, base * 2), gA = c.l1 * norm, gB = c.l2 * norm, gR = 1.6f * c.ring, gS = 0.9f * c.sub, gN = 0.7f * c.noise;
            float a = x.aNow;
            for (int i = 0; i < n; i++) {
                a += da;
                const float ya = A.at(x.p1), yb = B.at(x.p2);
                float y = gA * ya + gB * yb + gR * ya * yb;
                if (fg > 0) { y += fg * (gA * A.at(x.p3) + gB * B.at(x.p4)); x.p3 += f1; if (x.p3 >= 1) x.p3 -= 1; x.p4 += f2; if (x.p4 >= 1) x.p4 -= 1; }
                if (gS > 0) { y += gS * softClip(1.6f * fastSin(x.ps)); x.ps += subI; if (x.ps >= 1) x.ps -= 1; }
                if (gN > 0) y += gN * polar(rng);
                x.p1 += i1; if (x.p1 >= 1) x.p1 -= 1;
                x.p2 += i2; if (x.p2 >= 1) x.p2 -= 1;
                out[i] += a * y;
            }
            x.aNow = aTo;
        }
    }
    struct Osc {
        const float *a, *b; float ga, gb, off; bool two;
        static float rd(const float* t, float ph) { const float x = ph * TN; const int i = int(x); return t[i] + (x - i) * (t[i + 1] - t[i]); }
        float at(float ph) const {
            float y = ga * rd(a, ph);
            if (two) { float q = off >= 0 ? ph + off : 2 * ph; if (q >= 1) q -= 1; y += gb * rd(b, q); }
            return y;
        }
    };
    static Osc osc(const Tables& T, int wave, float shape, float inc) {
        const int lev = Tables::level(inc);
        if (wave == 1) { const float w = clampf(0.5f + 0.47f * (2 * shape - 1), 0.03f, 0.97f); return Osc{T.at(W_SAW, lev), T.at(W_SAW, lev), 0.8f, -0.8f, w, true}; }
        static const int id[5] = {W_SAW, W_SAW, W_TRI, W_BUZZ, W_ORGAN};
        const float up = std::max(0.0f, 2 * shape - 1), dull = std::max(0.0f, 1 - 2 * shape);
        if (up > 0) return Osc{T.at(id[wave], lev), T.at(id[wave], std::min(NLEV - 1, lev + 2)), 1 - 0.4f * up, up, -1, true};              // up: an octave joins
        if (dull > 0) return Osc{T.at(id[wave], lev), T.at(id[wave], std::min(NLEV - 1, std::max(lev, int(7 + 5 * dull)))), 1 - dull, dull, 0, true};   // down: duller
        return Osc{T.at(id[wave], lev), T.at(id[wave], lev), 1, 0, 0, false};
    }

    // ---- frequency shifter: every partial moves by the same number of Hz, so chords turn into bells ----------------------------
    void shifter(float* L, float* R, int n, float mix) {
        mix = sat(mix);
        shNow += (1 - std::exp(-n / (0.01f * c.sr))) * (mix - shNow);
        if (shNow < 1e-4f && mix <= 0) return;
        static const float ka[4] = {0.6923878f, 0.9360654322959f, 0.9882295226860f, 0.9987488452737f}, kb[4] = {0.4021921162426f, 0.8561710882420f, 0.9722909545651f, 0.9952884791278f};
        const float inc = c.fhz / c.sr; const int dl = std::min(8000, int(0.085f * c.sr));
        for (int i = 0; i < n; i++) {
            const float x = 0.5f * (L[i] + R[i]) + c.ffb * softClip(fbuf[size_t((fW - dl) & 8191)]);
            float a = x, b = hz1;
            for (int k = 0; k < 4; k++) { const float qa = ka[k] * ka[k], qb = kb[k] * kb[k]; a = all2(hA[k], hAy[k], a, qa); b = all2(hB[k], hBy[k], b, qb); }
            hz1 = x;
            const float s = fastSin(fPh), co = fastSin(fPh + 0.25f);
            const float u = a * co - b * s, d = a * co + b * s;
            fPh += inc; fPh -= std::floor(fPh);
            fbuf[size_t(fW)] = u + 1e-20f; fW = (fW + 1) & 8191;
            const float r = lerp(u, d, c.fwide);
            L[i] = lerp(L[i], u, shNow); R[i] = lerp(R[i], r, shNow);
        }
    }
    float chV = -1, chS = -1, chShape[NB]{};
    float shNow = 0, hAy[4][2]{}, hBy[4][2]{};
    static inline float all2(float* xz, float* yz, float x, float a2) {          // y[n] = a2 (x[n] + y[n-2]) - x[n-2]
        const float y = a2 * (x + yz[1]) - xz[1];
        xz[1] = xz[0]; xz[0] = x; yz[1] = yz[0]; yz[0] = y;
        return y;
    }
};
} // namespace vb
