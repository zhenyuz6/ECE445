#pragma once
#include <array>
#include <charconv>
#include <cstdint>
#include <iomanip>
#include <sstream>
#include <string>
#include <string_view>

namespace nose {
struct Sample { std::array<std::int64_t, 17> v{}; };

inline bool parse(std::string_view line, Sample& result) {
    Sample candidate;
    for (std::size_t i = 0; i < candidate.v.size(); ++i) {
        const auto comma = line.find(',');
        if ((i < 16 && comma == line.npos) || (i == 16 && comma != line.npos)) return false;
        auto field = line.substr(0, comma);
        while (!field.empty() && (field.front() == ' ' || field.front() == '\t')) field.remove_prefix(1);
        while (!field.empty() && (field.back() == ' ' || field.back() == '\r')) field.remove_suffix(1);
        if (field.empty()) return false;
        const auto converted = std::from_chars(field.data(), field.data() + field.size(), candidate.v[i]);
        if (converted.ec != std::errc{} || converted.ptr != field.data() + field.size()) return false;
        if (candidate.v[i] < (i == 10 ? INT32_MIN : 0LL) ||
            candidate.v[i] > (i == 10 ? INT32_MAX : UINT32_MAX)) return false;
        if (i < 16) line.remove_prefix(comma + 1);
    }
    for (int i = 1; i <= 4; ++i) if (candidate.v[i] > 4095) return false;
    for (int i = 12; i <= 14; ++i) if (candidate.v[i] > 1) return false;
    if (candidate.v[11] > 10000) return false;
    result = candidate;
    return true;
}

inline std::string format(const Sample& s) {
    const auto& v = s.v;
    std::ostringstream out;
    out << std::fixed << std::setprecision(2) << "MCU=" << v[0] << "ms raw=[";
    for (int i = 1; i <= 4; ++i) out << (i == 1 ? "" : ",") << v[i];
    out << "] mV=[";
    for (int i = 5; i <= 8; ++i) {
        out << (i == 5 ? "" : ",");
        if (v[13]) out << v[i]; else out << "N/A";
    }
    out << "] T=";
    if (v[14]) out << static_cast<double>(v[10]) / 100.0 << "C RH="
                   << static_cast<double>(v[11]) / 100.0 << '%';
    else out << "N/A RH=N/A";
    out << " VDDA=";
    if (v[13]) out << v[9] << "mV"; else out << "N/A";
    out << " valid(ADC/V/SHT)=" << v[12] << '/' << v[13] << '/' << v[14]
        << " err(ADC/SHT)=" << v[15] << '/' << v[16];
    return out.str();
}

inline std::string escape(std::string_view text) {
    std::ostringstream out;
    for (const unsigned char c : text) {
        if (c >= 32 && c <= 126) out << c;
        else out << "\\x" << std::hex << std::uppercase << std::setw(2)
                 << std::setfill('0') << static_cast<unsigned int>(c);
    }
    return out.str();
}
} // namespace nose
