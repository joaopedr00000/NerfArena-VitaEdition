#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <cstddef>
namespace NerfMatrix50 {
// Numeric bit keys: signed zeros and all floating-point representations
// remain distinct. No object pointers, map epoch or GL state retained.
template<std::size_t N, std::size_t Slots=4>
struct Cache {
    struct Entry { bool valid=false; std::array<std::uint32_t,N> key{}; std::array<float,16> value{}; };
    std::array<Entry,Slots> entries{};
    std::size_t next=0;
    unsigned hits=0, misses=0;
    template<class Build>
    void get(const std::array<std::uint32_t,N>& key,float* out,Build build) {
        for(const auto& e:entries) if(e.valid && e.key==key) {
            std::memcpy(out,e.value.data(),sizeof(float)*16);++hits;return;
        }
        auto& e=entries[next++%Slots];
        build(e.value.data());e.key=key;e.valid=true;++misses;
        std::memcpy(out,e.value.data(),sizeof(float)*16);
    }
};
inline std::uint32_t Bits(float x){std::uint32_t n;std::memcpy(&n,&x,sizeof(n));return n;}
}
