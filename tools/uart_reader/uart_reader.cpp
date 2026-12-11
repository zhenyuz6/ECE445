#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include "sensor_csv.hpp"
#include <algorithm>
#include <chrono>
#include <cctype>
#include <fstream>
#include <iostream>
#include <stdexcept>

namespace {
volatile LONG stopping = 0;
BOOL WINAPI on_control(DWORD event) {
    if (event == CTRL_C_EVENT || event == CTRL_BREAK_EVENT) {
        InterlockedExchange(&stopping, 1);
        return TRUE;
    }
    return FALSE;
}
struct Port {
    HANDLE h = INVALID_HANDLE_VALUE;
    ~Port() { if (h != INVALID_HANDLE_VALUE) CloseHandle(h); }
};
std::string stamp() {
    SYSTEMTIME t{}; GetLocalTime(&t);
    std::ostringstream s;
    s << '[' << std::setfill('0') << std::setw(2) << t.wHour << ':'
      << std::setw(2) << t.wMinute << ':' << std::setw(2) << t.wSecond << "] ";
    return s.str();
}
[[noreturn]] void fail(const std::string& operation) {
    throw std::runtime_error(operation + " failed (Windows error " + std::to_string(GetLastError()) + ").");
}
unsigned int number(const std::string& value, const char* name, bool zero_allowed = false) {
    unsigned int n = 0;
    const auto r = std::from_chars(value.data(), value.data() + value.size(), n);
    if (r.ec != std::errc{} || r.ptr != value.data() + value.size() || (!zero_allowed && !n))
        throw std::runtime_error(std::string("Invalid ") + name + ": " + value);
    return n;
}
void list_ports() {
    char target[4096];
    for (int i = 1; i <= 256; ++i) {
        const auto name = "COM" + std::to_string(i);
        if (QueryDosDeviceA(name.c_str(), target, static_cast<DWORD>(sizeof target)))
            std::cout << name << "  " << target << '\n';
    }
}
}

int main(int argc, char** argv) {
    std::cout << std::unitbuf;
    std::cerr << std::unitbuf;
    std::string name = "COM3", log_path;
    unsigned int baud = 115200, duration = 0;
    bool raw = false, hex = false;
    try {
        for (int i = 1; i < argc; ++i) {
            const std::string arg = argv[i];
            const auto next = [&]() -> std::string {
                if (i + 1 >= argc) throw std::runtime_error("Missing value after " + arg);
                return argv[++i];
            };
            if (arg == "--port") name = next();
            else if (arg == "--baud") baud = number(next(), "baud rate");
            else if (arg == "--duration") duration = number(next(), "duration", true);
            else if (arg == "--log") log_path = next();
            else if (arg == "--raw") raw = true;
            else if (arg == "--hex") hex = true;
            else if (arg == "--list") { list_ports(); return 0; }
            else if (arg == "--help" || arg == "-h") {
                std::cout << "UART reader for ElectronicNose (receive only)\n"
                    "Defaults: COM3, 115200 baud, 8N1, no flow control; Ctrl+C stops.\n"
                    "Options: --port COMn --baud N --raw --hex --duration SECONDS --log FILE --list\n"
                    "--raw: original UART lines. --hex: additionally display received bytes.\n"
                    "--duration 0: unlimited. --log: append original received bytes to FILE.\n";
                return 0;
            } else throw std::runtime_error("Unknown option: " + arg);
        }
        std::transform(name.begin(), name.end(), name.begin(), [](unsigned char c) { return static_cast<char>(std::toupper(c)); });
        if (name.size() < 4 || name.substr(0, 3) != "COM") throw std::runtime_error("Use a port name such as COM3.");
        number(name.substr(3), "COM port");

        std::ofstream log;
        if (!log_path.empty()) {
            log.open(log_path, std::ios::binary | std::ios::app);
            if (!log) throw std::runtime_error("Cannot open log file: " + log_path);
        }
        Port port;
        const auto device = "\\\\.\\" + name;
        port.h = CreateFileA(device.c_str(), GENERIC_READ | GENERIC_WRITE, 0, nullptr,
                             OPEN_EXISTING, 0, nullptr);
        if (port.h == INVALID_HANDLE_VALUE) {
            const auto error = GetLastError();
            std::cerr << "Cannot open " << name << " (Windows error " << error << ").\n";
            if (error == ERROR_ACCESS_DENIED || error == ERROR_SHARING_VIOLATION)
                std::cerr << "Close Tera Term and any other serial monitor, then retry.\n";
            else if (error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND)
                std::cerr << "Adapter not found. Connect it and run Read-UART.cmd --list.\n";
            return 2;
        }
        DCB dcb{}; dcb.DCBlength = sizeof dcb;
        if (!GetCommState(port.h, &dcb)) fail("GetCommState");
        dcb.BaudRate = baud; dcb.ByteSize = 8; dcb.Parity = NOPARITY; dcb.StopBits = ONESTOPBIT;
        dcb.fBinary = TRUE; dcb.fParity = FALSE;
        dcb.fOutxCtsFlow = FALSE; dcb.fOutxDsrFlow = FALSE;
        dcb.fDtrControl = DTR_CONTROL_DISABLE; dcb.fRtsControl = RTS_CONTROL_DISABLE;
        dcb.fDsrSensitivity = FALSE; dcb.fTXContinueOnXoff = TRUE;
        dcb.fOutX = FALSE; dcb.fInX = FALSE; dcb.fErrorChar = FALSE;
        dcb.fNull = FALSE; dcb.fAbortOnError = FALSE;
        if (!SetCommState(port.h, &dcb)) fail("SetCommState");
        COMMTIMEOUTS timeouts{};
        timeouts.ReadIntervalTimeout = MAXDWORD;
        timeouts.ReadTotalTimeoutMultiplier = MAXDWORD;
        timeouts.ReadTotalTimeoutConstant = 200;
        if (!SetCommTimeouts(port.h, &timeouts)) fail("SetCommTimeouts");
        if (!SetConsoleCtrlHandler(on_control, TRUE)) fail("SetConsoleCtrlHandler");

        std::cerr << "Opened " << name << " at " << baud << " baud, 8N1, flow=none.\n"
            "Receive only: no commands sent; no MCU reset or firmware download.\n"
            "ADC order: MQ-3B, MQ135, MQ136, MQ138. Expected output: about 1 line/second.\n"
            "Press Ctrl+C to stop.\n";
        if (!log_path.empty()) std::cerr << "Appending original UART bytes to " << log_path << '\n';
        const auto started = std::chrono::steady_clock::now();
        auto last_byte = started;
        std::uint64_t bytes = 0, lines = 0, samples = 0;
        DWORD seen_errors = 0;
        unsigned int next_notice = 5;
        std::string pending;
        bool discarding = false;
        int status = 0;
        while (InterlockedCompareExchange(&stopping, 0, 0) == 0) {
            const auto now = std::chrono::steady_clock::now();
            if (duration && now - started >= std::chrono::seconds(duration)) break;
            char data[1024]; DWORD received = 0;
            if (!ReadFile(port.h, data, static_cast<DWORD>(sizeof data), &received, nullptr)) {
                std::cerr << "Serial read failed (Windows error " << GetLastError()
                          << "). Adapter may have been disconnected.\n";
                status = 3; break;
            }
            DWORD errors = 0; COMSTAT comm{};
            if (!ClearCommError(port.h, &errors, &comm)) fail("ClearCommError");
            if (errors & ~seen_errors) {
                std::cerr << "Serial line error mask=0x" << std::hex << errors << std::dec
                    << " (BREAK=0x10, FRAME=0x08, PARITY=0x04, OVERRUN=0x02, RXOVER=0x01).\n";
                seen_errors |= errors;
            }
            if (received) {
                bytes += received; last_byte = std::chrono::steady_clock::now(); next_notice = 5;
                if (log.is_open()) {
                    log.write(data, received); log.flush();
                    if (!log) throw std::runtime_error("UART log write failed.");
                }
                if (hex) {
                    std::cout << stamp() << "HEX ";
                    for (DWORD i = 0; i < received; ++i)
                        std::cout << std::hex << std::uppercase << std::setfill('0') << std::setw(2)
                                  << static_cast<unsigned int>(static_cast<unsigned char>(data[i])) << ' ';
                    std::cout << std::dec << '\n';
                }
                for (DWORD i = 0; i < received; ++i) {
                    const char c = data[i];
                    if (c == '\r' || c == '\n') {
                        if (!pending.empty() && !discarding) {
                            ++lines;
                            nose::Sample sample;
                            const bool valid = nose::parse(pending, sample);
                            if (valid) ++samples;
                            if (raw) std::cout << pending << '\n';
                            else if (valid) std::cout << stamp() << nose::format(sample) << '\n';
                            else std::cout << stamp() << "TEXT " << nose::escape(pending) << '\n';
                        }
                        pending.clear(); discarding = false;
                    } else if (!discarding) {
                        pending += c;
                        if (pending.size() > 4096) {
                            std::cerr << "Received more than 4096 bytes without a line ending; resynchronizing.\n";
                            pending.clear(); discarding = true;
                        }
                    }
                }
            }
            const auto idle = std::chrono::duration_cast<std::chrono::seconds>(
                std::chrono::steady_clock::now() - last_byte).count();
            if (idle >= next_notice) {
                std::cerr << "Waiting: no UART bytes for " << idle << "s. Total bytes=" << bytes
                          << ", sensor rows=" << samples << ".\n";
                next_notice += 30;
            }
        }
        if (!pending.empty() && !discarding)
            std::cerr << "Partial line (no terminator): " << nose::escape(pending) << '\n';
        std::cerr << "Stopped. Received bytes=" << bytes << ", lines=" << lines
                  << ", sensor rows=" << samples << ".\n";
        return status;
    } catch (const std::exception& error) {
        std::cerr << "Error: " << error.what() << '\n';
        return 1;
    }
}
