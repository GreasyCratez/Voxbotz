// The checks. Run by tools/run_probe.py, part by part, side by side:
//   probe core | bends | live | stress <rate> | programs <k> <of> [--wav] | speed
#include "probe.h"
#include <map>
static double centre(const std::vector<float>& x, size_t a, size_t b) {            // spectral centre from the slope: rms(diff)/rms
    double s = 0, d = 0; for (size_t i = a + 1; i < std::min(b, x.size()); i++) { s += double(x[i]) * x[i]; const double q = x[i] - x[i - 1]; d += q * q; }
    return s > 0 ? std::sqrt(d / s) * rate / 6.2832 : 0;
}
static double pitchOf(const std::vector<float>& x, size_t a, double lo, double hi) {  // strongest repeat, Hz
    double best = -1, f = 0; const size_t W = 8192; if (a + W * 2 > x.size()) return 0;
    for (int L = int(rate / hi); L <= int(rate / lo); L++) { double s = 0, e = 1e-12; for (size_t i = 0; i < W; i++) { s += double(x[a + i]) * x[a + i + size_t(L)]; e += double(x[a + i + size_t(L)]) * x[a + i + size_t(L)]; } s /= std::sqrt(e); if (s > best * 1.02) { best = s; f = rate / L; } }
    return f;
}
static double differs(const std::vector<float>& a, const std::vector<float>& b) { double s = 0, e = 1e-12; const size_t n = std::min(a.size(), b.size()); for (size_t i = 0; i < n; i++) { const double d = a[i] - b[i]; s += d * d; e += double(a[i]) * a[i]; } return std::sqrt(s / e); }
static void plain() { setp(kens, 0); setp(krmix, 0); setp(kdmix, 0); setp(kspread, 0); setp(ksource, 1); }
static std::vector<float> render(void (*set)(), double sec = 1.6, int note = 57) { fresh(); plain(); set(); record = true; run(0.1); on(note); run(sec); off(note); run(0.5); return tape; }

static void core() {
    check(NWORDS == romWords, "the ROM was made for this word list");
    for (int w = 1; w < NWORDS; w++) { const int n = int(romAt[w + 1] - romAt[w]); if (n < 8 || n > 120 || romHold[w] >= n) { std::printf("FAIL word %s: %d frames, holds at %d\n", wordNames[w], n, romHold[w]); failures++; } }
    // silence before a key, sound with one, silence again after
    fresh(); plain(); record = true; run(0.5); check(rms(tape) < 1e-6, "silent before a key"); tape.clear(); on(57); run(1.0); const double lv = rms(tape); std::printf("word level %.3f\n", lv); check(lv > 0.02, "a key speaks with no track running"); off(57); run(3); tape.clear(); run(0.5); check(rms(tape) < 1e-5, "silent after the key");
    // pitch follows the key, held vowel stays
    for (int note : {45, 57, 69}) { fresh(); plain(); setp(kinflect, 0); setp(ko2lev, 0); setp(kfat, 0); setp(ksub, 0); setp(knoise, 0); words({"We"}); record = true; on(note); run(1.6); const double f = pitchOf(tape, tape.size() - 20000, 60, 700), want = 440 * std::exp2((note - 69) / 12.0); std::printf("note %d: %.1f Hz (want %.1f)\n", note, f, want); check(std::fabs(12 * std::log2(f / want)) < 0.5, "pitch"); check(rms(tape, tape.size() - 8000) > 0.01, "a held key holds the vowel"); }
    // each key speaks the next word
    { fresh(); plain(); words({"Say", "Robot", "You"}); int seen[4] = {0}; for (int k = 0; k < 4; k++) { on(57); seen[k] = plugin->eng.say.word; run(0.25); off(57); run(0.6); } check(seen[0] == 0 && seen[1] == 1 && seen[2] == 2 && seen[3] == 0, "each key speaks the next word"); }
    { fresh(); plain(); words({"Say", "Robot", "You"}); block(64, {E{0, {0x90, 57, 100}}, E{3, {0x90, 60, 100}}, E{9, {0x90, 64, 100}}}); check(plugin->eng.say.word == 0, "a chord speaks one word"); }
    { fresh(); plain(); words({"Say", "Robot", "You"}); setp(ktrig, 1); on(57); int most = 0; for (int i = 0; i < 40; i++) { run(0.05); most = std::max(most, plugin->eng.say.word); } check(most == 2 && plugin->eng.say.waiting, "a sentence runs to its last word and holds"); }
    { fresh(); plain(); words({}); on(57); run(0.5); off(57); check(true, "no words"); }
    // chords: number of voices
    { std::map<int, int> want{{0, 1}, {1, 2}, {3, 4}, {9, 5}, {13, 4}, {14, 5}}; for (auto& q : want) { fresh(); plain(); setp(kchord, float(q.first)); on(57); run(0.3); int n = 0; for (auto& v : plugin->eng.v) n += v.active(); if (n != q.second) { std::printf("chord %d: %d voices\n", q.first, n); check(false, "chord size"); } } }
    // the controls do something: each compared with the plain word
    const auto base = render([] {});
    struct T { const char* n; void (*f)(); double least; };
    static const T list[] = {
        {"Shift", [] { setp(kshift, 7); }, .2}, {"Speed", [] { setp(kspeed, 60); }, .2}, {"Slur", [] { setp(kslur, 100); }, .05},
        {"Diction", [] { setp(kdiction, 100); }, .05}, {"Inflect", [] { setp(kinflect, 100); }, .05}, {"Accent", [] { setp(kaccent, 100); }, .1}, {"Bands", [] { setp(kbands, 0); }, .1},
        {"Width", [] { setp(kwidth, 100); }, .1}, {"Tilt", [] { setp(ktilt, 80); }, .1}, {"Patch", [] { setp(kpatch, 1); }, .2}, {"Stretch", [] { setp(kstretch, 60); }, .1}, {"Ring On", [] { setp(kreso, 90); }, .1},
        {"Motion", [] { setp(kmdepth, 60); setp(kmrate, 3); }, .1}, {"Shifter", [] { setp(kfmix, 100); setp(kfhz, 90); }, .2}, {"Choir", [] { setp(kchoir, 80); }, .1}, {"Talk Box", [] { setp(ktalkbox, 80); }, .1}, {"Computer", [] { setp(kcompute, 80); }, .1},
        {"Band 4", [] { setp(kl4, -36); }, .01}, {"Osc wave", [] { setp(ko1wave, 3); }, .1}, {"Ring Mod", [] { setp(kring, 100); }, .1}, {"Beat Gate", [] { setp(kbgate, 100); setp(kbeat, 7); setp(kbdecay, 30); }, .2}, {"Stutter", [] { setp(kstutter, 2); }, .1},
        {"Rise", [] { setp(krise, 300); }, .1}, {"Fall", [] { setp(kfall, 3000); }, .1}, {"Low", [] { setp(klow, 12); }, .05}, {"Drive", [] { setp(kdrive, 90); }, .05}, {"Vibrato", [] { setp(kvib, 100); setp(kvdelay, 0); }, .1}, {"Synth Thru", [] { setp(kcthru, 100); }, .1}};
    for (auto& t : list) { const double d = differs(base, render(t.f)); if (d < t.least) { std::printf("FAIL %s hardly changes the sound (%.3f)\n", t.n, d); failures++; } }
    { const auto a = render([] { words({"Space"}); setp(khiss, 0); }), b = render([] { words({"Space"}); setp(khiss, 100); }); check(differs(a, b) > 0.1 && centre(b, 4410, 13000) > centre(a, 4410, 13000), "S Sounds"); }
    { fresh(); plain(); words({"Say"}); record = true; on(57); run(0.6); check(rms(tape) > 0.01, "a note in the first block after a change still speaks"); }
    // giant and mouse, choir vowels
    { const auto a = render([] { setp(kshift, -7); }), b = render([] { setp(kshift, 7); }); const double ca = centre(a, 0, a.size()), cb = centre(b, 0, b.size()); std::printf("shift: centre %.0f / %.0f / %.0f Hz\n", ca, centre(base, 0, base.size()), cb); check(cb > ca * 1.3, "Shift moves the mouth"); }
    { const auto a = render([] { setp(kvocode, 0); setp(kchoir, 90); setp(kvowel, 0); }), b = render([] { setp(kvocode, 0); setp(kchoir, 90); setp(kvowel, 100); }); std::printf("choir: %.3f / %.3f, centre %.0f / %.0f\n", rms(a), rms(b), centre(a, 0, a.size()), centre(b, 0, b.size())); check(rms(a) > 0.01 && centre(b, 0, b.size()) > centre(a, 0, a.size()) * 1.15 && rms(a) < 0.2 && rms(b) < 0.2, "the choir sings without words, Oo is darker than Ee"); }
    // freeze: the mouth stops moving
    { fresh(); plain(); setp(ktrig, 2); on(57); run(0.4); setp(kfreeze, 1); run(0.2); float g[NB]; std::copy(plugin->eng.gs, plugin->eng.gs + NB, g); run(0.6); float d = 0; for (int k = 0; k < NB; k++) d = std::max(d, std::fabs(g[k] - plugin->eng.gs[k])); check(d < 1e-3f, "Freeze holds the mouth still"); }
    // state: parameters come back
    { fresh(); setp(kw3, 40); setp(kshift, -5.5f); std::vector<uint8_t> s = plugin->internalSaveState(); fresh(); check(plugin->internalLoadState(s.data(), s.size()), "state loads"); check(plugin->get(kw3) == 40 && std::fabs(plugin->get(kshift) + 5.5f) < 0.01f, "state comes back"); }
    // odd MIDI
    fresh(); for (int i = 0; i < 4000; i++) { uint32_t h = hash32(uint32_t(i)); uint8_t st = uint8_t(0x80 | ((h & 7) << 4) | ((h >> 4) & 15)); block(1 + int((h >> 8) % 300), {E{int((h >> 20) % 64), {st, uint8_t((h >> 12) & 127), uint8_t((h >> 16) & 127)}}}); }
}

static std::vector<float> voiceLike(double f0, double sec) {                       // a buzz through a moving vowel, with gaps and hiss
    std::vector<float> x(size_t(sec * rate)); double ph = 0; float a = 0, b = 0, c = 0, d = 0; uint32_t r = 7;
    for (size_t i = 0; i < x.size(); i++) { const double t = i / rate; ph += f0 / rate; ph -= std::floor(ph); const float s = float(2 * ph - 1), F = float(500 + 300 * std::sin(6.2832 * 1.7 * t)); const float k = 6.2832f * F / float(rate); b += k * a; a += k * (s - b - 0.2f * a); d += 3 * k * c; c += 3 * k * (s - d - 0.2f * c); const double g = std::fmod(t, 0.5); r = r * 1664525u + 1013904223u; x[i] = g < 0.32 ? 0.12f * (a + 0.6f * c) : g < 0.40 ? 0.05f * (float(r >> 8) / 8388608.0f - 1) : 0.0f; }
    return x;
}
static void live() {
    sendBus = new Bus();
    // an insert on a track: the voice speaks and no word is said
    fresh(); plain(); setp(ksource, 0); feed[0] = voiceLike(130, 4); feeding[0] = true; run(0.5); check(plugin->eng.who() == 2, "Auto turns to the live track"); record = true; run(0.5); check(rms(tape) < 1e-4, "live voice, no key: silent"); on(57); run(1.5); const double lv = rms(tape, size_t(0.8 * rate)); std::printf("live level %.3f\n", lv); check(lv > 0.015, "the live track opens the synth");
    // the track stops: back to the words
    feeding[0] = false; run(1.5); check(plugin->eng.who() == 1, "Auto goes back to the words when the insert is gone");
    // follow: sings the voice's tune with no keys
    for (double f0 : {110.0, 196.0}) { fresh(); plain(); setp(ksource, 0); setp(kfollow, 100); setp(ksnap, 1); setp(ko2lev, 0); setp(kfat, 0); setp(ksub, 0); setp(knoise, 0); setp(kinflect, 0); feed[0] = voiceLike(f0, 4); feeding[0] = true; run(1.5); std::printf("follow %.0f Hz: heard %.2f, wants %.2f\n", f0, plugin->eng.heard, 69 + 12 * std::log2(f0 / 440)); check(std::fabs(plugin->eng.heard - (69 + 12 * std::log2(f0 / 440))) < 0.6, "the ear hears the pitch"); record = true; run(1.0); std::printf("follow level %.3f\n", rms(tape)); check(rms(tape) > 0.008, "Follow sings with no key"); }
    // the other track is the synth
    fresh(); plain(); setp(kcsrc, 1); setp(ktrig, 2); std::vector<float> saw(44100, 0.0f); for (size_t i = 0; i < saw.size(); i++) saw[i] = float(0.3 * (2 * std::fmod(i * 110.0 / rate, 1.0) - 1)); feed[1] = saw; feeding[1] = true; run(0.2); on(57); record = true; run(1.5); const double tl = rms(tape); std::printf("track as synth level %.3f\n", tl); check(tl > 0.01, "a track is the synth"); feeding[1] = false; run(1); tape.clear(); run(0.5); check(rms(tape) < 2e-3, "no track, no synth");
    // both at once: voice lane and synth lane
    fresh(); plain(); setp(ksource, 2); setp(kcsrc, 1); feed[0] = voiceLike(130, 4); feed[1] = saw; feeding[0] = feeding[1] = true; run(0.5); record = true; run(1.5); std::printf("track speaks through track %.3f\n", rms(tape)); check(rms(tape) > 0.005, "one track speaks through another, no keys");
    // a take: record, play, save, load
    fresh(); plain(); setp(ksource, 2); feed[0] = voiceLike(130, 4); feeding[0] = true; run(0.3); setp(krec, 1); run(2.0); setp(krec, 0); run(0.1); feeding[0] = false; const int len = plugin->eng.takes[0].len; std::printf("take: %d frames\n", len); check(len > 150 && len <= 201, "two seconds of take");
    setp(ksource, 3); run(0.5); tape.clear(); record = true; on(57); run(1.5); const double tk = rms(tape); check(tk > 0.01, "the take speaks"); off(57); run(0.5);
    { std::vector<uint8_t> s = plugin->internalSaveState(); std::vector<uint8_t> was(plugin->eng.takes[0].d, plugin->eng.takes[0].d + size_t(len) * kTakeStep); fresh(); check(plugin->internalLoadState(s.data(), s.size()), "load with a take"); run(0.1); check(plugin->eng.takes[0].len == len && !std::memcmp(was.data(), plugin->eng.takes[0].d, was.size()), "the take comes back"); for (size_t cut : {size_t(3), s.size() / 2, s.size() - 5}) { fresh(); plugin->internalLoadState(s.data(), cut); run(0.1); } }
    // eight seconds: the switch goes back by itself
    fresh(); setp(ksource, 2); feeding[0] = true; run(0.3); setp(krec, 1); run(8.6); check(plugin->get(krec) < 0.5f && plugin->eng.takes[0].len == kTakeFrames, "a full take stops recording");
    // rough input
    fresh(); feed[0].assign(4410, 0.0f); for (size_t i = 0; i < 4410; i++) feed[0][i] = i % 97 == 0 ? INFINITY : i % 53 == 0 ? NAN : (i & 1 ? 9.0f : -9.0f); feed[1] = feed[0]; feeding[0] = feeding[1] = true; setp(kcsrc, 2); setp(kvthru, 100); setp(kcthru, 100); on(57); run(1.0);
}

static void bends() {
    // Bend at Stock: bit for bit the plain plugin, whatever the other seven knobs say
    for (int prog : {0, 7, 24, 34, 44}) {
        std::vector<float> a, b;
        for (int k = 0; k < 2; k++) { fresh(prog); setp(kbent, 0); if (k) { setp(kb_cross, 100); setp(kb_leak, 100); setp(kb_howl, 100); setp(kb_starve, 100); setp(kb_xtal, 100); setp(kb_rot, 100); setp(kb_rom, 2); } else for (int i = kb_cross; i <= kb_rom; i++) setp(i, 0); record = true; on(50); run(1); on(57); run(0.6); off(50); off(57); run(0.8); (k ? b : a) = tape; }
        check(a.size() == b.size() && !std::memcmp(a.data(), b.data(), a.size() * sizeof(float)), "Bend at Stock is bit-identical");
    }
    // each bend alone does something, and stays sane for 20 seconds
    const char* names[] = {"Cross", "Leak", "Howl", "Starve", "Xtal", "Bit Rot"};
    auto say = [](int id, float v) { fresh(); plain(); setp(ktrig, 2); setp(kbent, 1); if (id >= 0) setp(id, v); record = true; on(50); run(2.0); };
    say(-1, 0); const auto base = tape; const double lv = rms(base);
    for (int i = 0; i < 6; i++) for (float v : {25.0f, 100.0f}) { say(kb_cross + i, v); const double d = differs(base, tape), r = 20 * std::log10(rms(tape) / lv); std::printf("%-8s %3.0f: change %.2f, level %+.1f dB\n", names[i], v, d, r); check(d > (v > 50 ? 0.15 : 0.02), names[i]); check(r > -14 && r < 9, "bend level"); }
    for (float v : {1.0f, 2.0f}) { say(kb_rom, v); check(differs(base, tape) > 0.1, "ROM"); }
    fresh(); plain(); setp(kbent, 1); for (int i = kb_cross; i <= kb_rot; i++) setp(i, 100); setp(kb_rom, 2); setp(kffb, 90); setp(kfmix, 100); setp(kdfb, 95); setp(kdmix, 80); on(40); on(47); run(20); record = true; run(1); std::printf("everything bent, 20 s: rms %.3f\n", rms(tape)); off(40); off(47); for (int i = kb_cross; i <= kb_rom; i++) setp(i, 0); setp(kbent, 0); setp(kffb, 0); setp(kdfb, 0); run(6); tape.clear(); run(1); std::printf("after: %.6f\n", rms(tape)); check(rms(tape) < 1e-3, "it calms down again");
}

static void stress(double r) {
    rate = r; if (!sendBus) sendBus = new Bus(); feed[0] = voiceLike(150, 2); feed[1] = voiceLike(80, 1.3);
    fresh(); uint32_t s = uint32_t(r);
    auto rnd = [&] { s = s * 1664525u + 1013904223u; return float(s >> 8) / 16777216.0f; };
    for (int i = 0; i < 6000; i++) {
        if (i % 40 == 0) { feeding[0] = rnd() > 0.4f; feeding[1] = rnd() > 0.5f; playing = rnd() > 0.4f; bpm = 40 + 200 * rnd(); }
        for (int k = 0; k < 3; k++) { const int id = int(rnd() * kSound); const auto& d = plugin->param(id); const float u = rnd(); setp(id, u < 0.2f ? d.min : u > 0.8f ? d.max : d.min + (d.max - d.min) * rnd()); }
        if (i % 700 == 699) plugin->setProgram(int(rnd() * 70));
        const int n = 1 + int(rnd() * 511), note = 24 + int(rnd() * 72);
        block(n, {E{0, {uint8_t(rnd() > 0.45f ? 0x90 : 0x80), uint8_t(note), 100}}, E{n / 2, {0xB0, uint8_t(rnd() > 0.5f ? 1 : 64), uint8_t(rnd() * 127)}}});
    }
    std::printf("stress %.0f: ok, %.1f s of sound\n", r, double(rendered) / r);
}

static void programs(int part, int of, bool wavs) {
    const int n = int(sizeof(factoryBank) / sizeof(factoryBank[0]));
    char nm[64]; std::snprintf(nm, sizeof(nm), "build/levels_%d.txt", part); FILE* f = std::fopen(nm, "wb"); must(f, "levels file");
    for (int i = part; i < n; i += of) {
        fresh(i); const std::string name = factoryBank[i].name;
        const bool low = plugin->get(koctave) <= -2 || plugin->get(kkmode) == 1, one = low || plugin->get(kchord) > 0.5f; bpm = 104; playing = true;
        record = true;
        for (int k = 0; k < 4; k++) { const int root[] = {57, 53, 60, 55}; std::vector<int> ks = one ? std::vector<int>{root[k] - (low ? 0 : 0)} : std::vector<int>{root[k], root[k] + (k == 0 ? 3 : 4), root[k] + 7}; for (int q : ks) on(q); run(1.05); for (int q : ks) off(q); run(0.12); }
        const size_t end = tape.size(); run(1.5);
        double s = 0, pk = 0; long c = 0; const size_t w = 2205; double loud = 0; std::vector<double> lv;
        for (size_t a = 0; a + w < end; a += w) { double e = 0; for (size_t j = a; j < a + w; j++) { e += 0.5 * (double(tape[j]) * tape[j] + double(tapeR[j]) * tapeR[j]); pk = std::max(pk, double(std::max(std::fabs(tape[j]), std::fabs(tapeR[j])))); } lv.push_back(e / w); loud = std::max(loud, e / w); }
        for (double e : lv) if (e > 0.03 * loud) { s += e; c++; }
        const double db = 10 * std::log10(1e-12 + s / std::max(1L, c));
        std::fprintf(f, "LEVEL\t%s\t%.2f\t%.4f\n", name.c_str(), db, pk);
        if (db < -40) { std::printf("FAIL %s is nearly silent (%.1f dB)\n", name.c_str(), db); failures++; }
        if (wavs) wav("build/demo/" + std::string(1, char('0' + (i + 1) / 10)) + char('0' + (i + 1) % 10) + " " + [&] { std::string q = name; for (char& ch : q) if (ch == ':') ch = '-'; return q; }() + ".wav");
    }
    std::fclose(f);
}

static void speed() {
    sendBus = new Bus(); feed[0] = voiceLike(150, 2); feed[1] = feed[0];
    auto time = [](const char* n, void (*set)(), int keys) { fresh(); set(); for (int i = 0; i < keys; i++) on(40 + 3 * i); run(1); spent = 0; const long a = rendered; run(6); std::printf("%-34s %.2f %% of real time\n", n, 100 * spent / (double(rendered - a) / rate)); };
    time("Hello Robot, 1 key", [] {}, 1); time("Hello Robot, 6 keys", [] {}, 6);
    time("live voice, follow, 6 keys", [] { feeding[0] = true; setp(kfollow, 50); }, 6);
    time("all robots, all effects, 12 keys", [] { feeding[0] = feeding[1] = true; setp(kcsrc, 2); setp(kchoir, 80); setp(ktalkbox, 80); setp(kcompute, 80); setp(kfat, 80); setp(kring, 50); setp(kfmix, 50); setp(kpmix, 50); setp(kdmix, 40); setp(kens, 4); setp(kdrive, 50); setp(kbent, 1); setp(kb_howl, 50); }, 12);
}
int main(int argc, char** argv) {
    const std::string w = argc > 1 ? argv[1] : "core";
    if (w == "core") core(); else if (w == "live") live(); else if (w == "bends") bends(); else if (w == "stress") stress(std::atof(argv[2]));
    else if (w == "programs") programs(std::atoi(argv[2]), std::atoi(argv[3]), argc > 4); else if (w == "speed") speed();
    std::printf("%s: %s\n", w.c_str(), failures ? "FAILED" : "passed"); return failures != 0;
}
