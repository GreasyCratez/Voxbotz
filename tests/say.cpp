// Renders every word of the dictionary (one key, no effects) so that a speech recogniser or a person can judge it.
//   say <folder> [param=value ...]
#include "probe.h"
int main(int argc, char** argv) {
    must(argc > 1, "folder");
    for (int w = 1; w < NWORDS; w++) {
        fresh();
        setp(kens, 0); setp(krmix, 0); setp(kspread, 0); setp(ko1wave, 3); setp(ko2lev, 0); setp(ksub, 0); setp(kfat, 0); setp(knoise, 0); setp(ksource, 1);
        for (int a = 2; a < argc; a++) { std::string s = argv[a]; auto q = s.find('='); for (int j = 0; j < Count; j++) if (s.substr(0, q) == plugin->param(j).id) setp(j, float(std::atof(s.c_str() + q + 1))); }
        setp(kw1, float(w)); for (int i = 1; i < 8; i++) setp(kw1 + i, 0);
        record = true; run(0.25); on(45); run(0.12); off(45); run(1.1);
        char name[256]; std::snprintf(name, sizeof(name), "%s/%02d.wav", argv[1], w); wav(name, false);
        if (w % 12 == 1) std::printf("%s rms %.3f\n", wordNames[w], rms(tape));
    }
}
