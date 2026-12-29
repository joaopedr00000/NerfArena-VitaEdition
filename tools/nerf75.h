#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
#include <arm_neon.h>
#endif

namespace Nerf75 {
// The tree stores indices into the live list. Preserve it only if every
// fixed leaf remains at exactly the same index. Bounds are checked separately.
template<class Flags,class List>
bool updateLeaves(Flags& flags,const List& lights) {
    bool rebuild=false;
    for(size_t i=lights.size();i<flags.size();++i) rebuild|=flags[i]!=0;
    flags.resize(lights.size());
    for(size_t i=0;i<lights.size();++i) {
        const bool fixed=lights[i]->bStatic() || lights[i]->bNoDelete();
        rebuild|=fixed!=bool(flags[i]);
        flags[i]=fixed;
    }
    return rebuild;
}
// Preserve the last large contiguous read. Small fragments do not repay
// an extra seek; a failed read always leaves the caller on the block path.
template<class Read>
bool completeFile(uint8_t* out,size_t size,const uint8_t* cached,int64_t offset,size_t len,Read read) {
    if(len<128*1024 || offset<0 || uint64_t(offset)>size || len>size-size_t(offset))
        return read(0,out,size);
    const size_t start=size_t(offset),end=start+len;
    if(start && !read(0,out,start)) return false;
    std::memcpy(out+start,cached,len);
    return end==size || read(end,out+end,size-end);
}
inline bool equal(const void* left,const void* right,std::size_t n) {
    auto a=static_cast<const uint8_t*>(left), b=static_cast<const uint8_t*>(right);
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
    while(n>=64) {
        if(n>=192) { __builtin_prefetch(a+128); __builtin_prefetch(b+128); }
        auto diff=veorq_u8(vld1q_u8(a),vld1q_u8(b));
        for(int j=16;j<64;j+=16)
            diff=vorrq_u8(diff,veorq_u8(vld1q_u8(a+j),vld1q_u8(b+j)));
        auto halves=vreinterpret_u32_u8(vorr_u8(vget_low_u8(diff),vget_high_u8(diff)));
        if(vget_lane_u32(halves,0)|vget_lane_u32(halves,1)) return false;
        a+=64; b+=64; n-=64;
    }
#endif
    return std::memcmp(a,b,n)==0;
}
// Each lane contains the horizontal 1:2:1 sum except for the two adjacent
// bytes. Static constant data is safe even on a worker's first call.
constexpr auto makeRows() {
    std::array<std::array<uint8_t,8>,256> rows{};
    for(unsigned b=0;b<256;++b)
        for(unsigned i=0;i<8;++i)
            rows[b][i]=uint8_t((((b<<1)>>i)&1)+2*((b>>i)&1)+((b>>(i+1))&1));
    return rows;
}
inline constexpr auto rows=makeRows();
inline void horizontal(const uint8_t* src,uint8_t* dst,int w) {
    int x=0;
    for(;x+8<=w;x+=8) {
        const int i=x/8;
        const unsigned b=src[i];
        std::memcpy(dst+x,rows[b].data(),8);
        dst[x]+=i ? src[i-1]>>7 : b&1;
        dst[x+7]+=x+8<w ? src[i+1]&1 : b>>7;
    }
    auto bit=[&](int i){return (src[i>>3]>>(i&7))&1;};
    for(;x<w;++x)
        dst[x]=uint8_t(bit(std::max(0,x-1))+2*bit(x)+bit(std::min(w-1,x+1)));
}

// Never replace the narrow slab test. Reject only boxes separated on an
// axis by more than the rounding margin on the normalized segment.
template<class Vec> struct Segment {
    float lo[3],hi[3];
    Segment(const Vec& a,const Vec& b):
        lo{std::min(a.x,b.x)-1.f,std::min(a.y,b.y)-1.f,std::min(a.z,b.z)-1.f},
        hi{std::max(a.x,b.x)+1.f,std::max(a.y,b.y)+1.f,std::max(a.z,b.z)+1.f} {}
    bool outside(const Vec& c,const Vec& e) const {
        return c.x+e.x<lo[0] || c.x-e.x>hi[0] ||
               c.y+e.y<lo[1] || c.y-e.y>hi[1] ||
               c.z+e.z<lo[2] || c.z-e.z>hi[2];
    }
};

// Static BSP light lists are immutable. A full membership mask, not a
// pointer hash, distinguishes lights that start or stop animating.
struct Group {
    std::array<uint32_t,8> mask{};
    int stamp=-100;
    bool supported=true, steady=false, moving=false;
    void add(unsigned i,bool animated,int update) {
        if(i>=mask.size()*32) { supported=false; return; }
        if(animated) { mask[i/32]|=uint32_t(1)<<(i%32); moving=true; }
        else { steady=true; stamp=std::max(stamp,update); }
    }
    bool mixed() const { return supported && steady && moving; }
};
inline unsigned baseHits=0,baseBuilds=0,peakPixels=0,peakLights=0,peakMap=0;
}
