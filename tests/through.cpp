// Sends every word recording of a folder through the live path (Voxbotz Send's bus), one held key: through <in> <out> [param=value]
#include "probe.h"
int main(int argc, char** argv) {
    must(argc > 2, "folders"); sendBus = new Bus();
    for (int w = 1; w < NWORDS; w++) {
        fresh();
        setp(kens, 0); setp(krmix, 0); setp(kspread, 0); setp(ko1wave, 3); setp(ko2lev, 0); setp(ksub, 0); setp(kfat, 0); setp(knoise, 0); setp(ksource, 2);
        for (int a = 3; a < argc; a++) { std::string s = argv[a]; auto q = s.find('='); for (int j = 0; j < Count; j++) if (s.substr(0, q) == plugin->param(j).id) setp(j, float(std::atof(s.c_str() + q + 1))); }
        char name[256]; std::snprintf(name, sizeof(name), "%s/%02d.wav", argv[1], w);
        feed[0].assign(11025, 0.0f); must(readWav(name, feed[0]), name); const double sec = double(feed[0].size()) / rate; feeding[0] = true;
        record = true; run(0.1); on(45); run(sec + 0.1); off(45); run(0.4);
        std::snprintf(name, sizeof(name), "%s/%02d.wav", argv[2], w); wav(name, false);
        if (w % 24 == 1) std::printf("%s rms %.3f\n", wordNames[w], rms(tape));
    }
}
