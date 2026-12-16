#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <string>

namespace NerfWire65 {
constexpr std::size_t MaxPacket=512;
// Generic bounded LSB-first bit archive. The exact v300 bunch layout
// must be verified against a PC capture before using it to send game packets.
struct Writer {
    std::array<uint8_t,MaxPacket> bytes{};
    std::size_t bits=0;
    bool ok=true;
    bool bit(bool value) {
        if(!ok || bits>=bytes.size()*8){ok=false;return false;}
        if(value) bytes[bits/8]|=uint8_t(1u<<(bits%8));
        ++bits;return true;
    }
    bool bounded(uint32_t value,uint32_t max) {
        if(!ok || !max || value>=max){ok=false;return false;}
        uint64_t partial=0;
        for(uint64_t mask=1;partial+mask<max;mask<<=1) {
            bool set=(value&mask)!=0;
            if(!bit(set))return false;
            if(set)partial+=mask;
        }
        return true;
    }
    bool finish(){return bit(true);}
    std::size_t size()const{return (bits+7)/8;}
};
struct Reader {
    const uint8_t* bytes=nullptr;
    std::size_t bits=0,pos=0;
    bool ok=false;
    Reader(const uint8_t* p,std::size_t n):bytes(p) {
        if(!p||!n||n>MaxPacket||!p[n-1])return;
        unsigned last=7;while(!(p[n-1]&(1u<<last)))--last;
        bits=(n-1)*8+last;ok=true;
    }
    bool bit(bool& value){
        if(!ok||pos>=bits){ok=false;return false;}
        value=(bytes[pos/8]&(1u<<(pos%8)))!=0;++pos;return true;
    }
    bool bounded(uint32_t max,uint32_t& value){
        value=0;if(!ok||!max){ok=false;return false;}
        uint64_t partial=0;
        for(uint64_t mask=1;partial+mask<max;mask<<=1){
            bool set=false;if(!bit(set))return false;
            if(set)partial+=mask;
        }
        value=uint32_t(partial);return true;
    }
};
// Only an explicitly selected RFC1918 test server can receive the
// captured initial datagram. No automated public-server traffic.
inline bool labAddress(uint32_t hostOrder) {
    return (hostOrder>>24)==10 || (hostOrder>>20)==0xac1 ||
           (hostOrder>>16)==0xc0a8;
}
inline std::string hex(const uint8_t* p,std::size_t n) {
    static const char table[]="0123456789abcdef";
    std::string out;if(!p||n>MaxPacket)return out;
    out.reserve(n*2);
    for(std::size_t i=0;i<n;++i){out+=table[p[i]>>4];out+=table[p[i]&15];}
    return out;
}
}
