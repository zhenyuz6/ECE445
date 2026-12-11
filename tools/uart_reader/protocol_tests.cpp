#include "sensor_csv.hpp"
#include <iostream>
#include <stdexcept>

void require(bool condition, const char* message) { if (!condition) throw std::runtime_error(message); }
int main() {
    try {
        nose::Sample s;
        require(nose::parse("1000,125,0,1,0,100,0,1,0,3285,2555,3983,1,1,1,0,0", s), "Valid firmware row rejected");
        require(s.v[0] == 1000 && s.v[1] == 125 && s.v[5] == 100, "ADC column mapping failed");
        require(nose::format(s).find("T=25.55C RH=39.83%") != std::string::npos, "Centi-unit conversion failed");
        require(nose::parse("4294967295,4095,0,0,0,3285,0,0,0,3285,-123,10000,1,1,1,0,0", s), "Signed temperature or uint32 uptime failed");
        require(nose::format(s).find("T=-1.23C RH=100.00%") != std::string::npos, "Negative temperature failed");
        require(nose::parse("1000,125,0,1,0,100,0,1,0,3285,2555,3983,1,0,0,5,3", s), "Invalid-status row rejected");
        require(nose::format(s).find("T=N/A RH=N/A") != std::string::npos, "Invalid SHT data presented as valid");
        require(nose::format(s).find("mV=[N/A,N/A,N/A,N/A]") != std::string::npos, "Stale ADC voltage presented as valid");
        const auto before = s.v;
        for (const auto* bad : {"abc123", "ms,adc0,adc1", "1,2,3", "1000,125,0,1,0,100,0,1,0,3285,2555,3983,1,1,1,0,0,9", "1000,5000,0,1,0,100,0,1,0,3285,2555,3983,1,1,1,0,0", "1000,125,0,1,0,100,0,1,0,3285,2555,3983,1,2,1,0,0", "1000,125,0,1,0,100,0,1,0,3285,2555,3983,1,1,1,0,"}) {
            require(!nose::parse(bad, s), "Malformed row accepted");
            require(s.v == before, "Malformed input changed output");
        }
        require(nose::escape(std::string("\0\xFF", 2)) == "\\x00\\xFF", "Binary diagnostics failed");
        std::cout << "PASS: firmware CSV mapping, centi-units, invalid flags, malformed input and binary diagnostics.\n";
        return 0;
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
