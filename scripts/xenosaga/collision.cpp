// Compile against the matching Project Zohar source release. Keep meshes private.
#include "x3_xc.h"
#include <fstream>
#include <iostream>
#include <iterator>
int main(int argc, char **argv) {
    if (argc != 2) return 1;
    std::ifstream file(argv[1], std::ios::binary);
    std::vector<uint8_t> bytes(std::istreambuf_iterator<char>(file), {});
    std::vector<uint8_t> payload;
    std::vector<x3::XcSection> sections;
    x3::XcHeader header;
    std::string error;
    if (!x3::xc_unpack(bytes.data(), bytes.size(), payload, error, &header)
        || !x3::xc_sections(header, payload.data(), payload.size(), sections, error)) {
        std::cerr << error << '\n'; return 1;
    }
    for (const auto &s : sections) {
        if (s.name == "id") {
            std::cout.write(reinterpret_cast<const char *>(payload.data() + s.offset), s.size);
            return !std::cout;
        }
    }
    return 2;
}
