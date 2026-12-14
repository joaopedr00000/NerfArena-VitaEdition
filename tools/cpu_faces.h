#pragma once
#include <cstdint>

namespace NerfScene {
// One synchronous mesh pass. Flush before the texture descriptor is
// updated, before a programmable draw, and before leaving the pass.
template<class Vertex>
struct Faces {
    static constexpr unsigned limit=32;
    Vertex vertices[3*limit];
    unsigned count=0;
    std::uint32_t flags=0;
    const void* texture=nullptr;
    bool different(const void* next, std::uint32_t state) const {
        return count && (texture!=next || flags!=state);
    }
    Vertex* begin(const void* next, std::uint32_t state) {
        texture=next;
        flags=state;
        return vertices+3*count;
    }
    template<class Emit>
    void flush(Emit emit) {
        if (count) emit(vertices,count,flags);
        count=0;
    }
};
}
