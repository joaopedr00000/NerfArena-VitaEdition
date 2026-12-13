#pragma once
#include <chrono>
#include <cstdint>

inline uint64_t sceKernelGetProcessTimeWide() {
    using namespace std::chrono;
    return duration_cast<microseconds>(steady_clock::now().time_since_epoch()).count();
}
