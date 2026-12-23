#pragma once
#include <vector>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <algorithm>
[[maybe_unused]] static bool readWav(const char* path, std::vector<float>& x) {       // 16-bit PCM, any channel count, first channel
    FILE* f = std::fopen(path, "rb"); if (!f) return false;
    std::fseek(f, 0, SEEK_END); long n = std::ftell(f); std::rewind(f);
    std::vector<uint8_t> d(static_cast<size_t>(n)); size_t got = std::fread(d.data(), 1, d.size(), f); std::fclose(f);
    if (got != d.size()) return false;
    int ch = 1;
    for (size_t p = 12; p + 8 <= d.size();) {
        uint32_t len; std::memcpy(&len, &d[p + 4], 4);
        if (!std::memcmp(&d[p], "fmt ", 4)) ch = d[p + 10];
        if (!std::memcmp(&d[p], "data", 4)) { for (size_t i = p + 8; i + 1 < std::min(d.size(), p + 8 + len); i += size_t(2 * ch)) { int16_t v; std::memcpy(&v, &d[i], 2); x.push_back(v / 32768.0f); } return true; }
        p += 8 + len + (len & 1);
    }
    return false;
}
