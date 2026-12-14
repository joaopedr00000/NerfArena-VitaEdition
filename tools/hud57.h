#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <cstddef>
#include <cmath>
#include <type_traits>
namespace NerfHud57 {
inline bool Outside(float x,float y,float w,float h,float vw,float vh) {
    return w>0 && h>0 && vw>0 && vh>0 &&
        std::isfinite(x) && std::isfinite(y) && std::isfinite(w) && std::isfinite(h) &&
        (x>=vw || y>=vh || x+w<=0 || y+h<=0);
}
// Only numeric vertices; no texture objects, GL pointers or borrowed
// frame arenas. A miss always rebuilds with the original arithmetic.
template<class Vertex,std::size_t Slots=256>
struct Geometry {
    static_assert(std::is_trivially_copyable_v<Vertex>);
    struct Entry { bool valid=false; std::array<float,11> key{}; Vertex vertices[6]; };
    Entry entries[Slots]{};
    std::size_t cursor=0;
    void Begin(){cursor=0;}
    Entry* Next(const std::array<float,11>& key,bool& hit) {
        hit=false;
        if(cursor>=Slots)return nullptr;
        auto& e=entries[cursor++];
        hit=e.valid && std::memcmp(e.key.data(),key.data(),sizeof(float)*key.size())==0;
        if(!hit){e.valid=false;e.key=key;}
        return &e;
    }
    static void Store(Entry* e,const Vertex* data) {
        if(e){std::memcpy(e->vertices,data,6*sizeof(Vertex));e->valid=true;}
    }
};
template<class Vertex>
bool SameQuad(const Vertex* a,const Vertex* b) {
    return std::memcmp(a,b,6*sizeof(Vertex))==0;
}
struct Stats { unsigned calls=0,submitted=0,offscreen=0,duplicates=0,geometryHits=0,geometryMisses=0; };
inline Stats stats;
}
