#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <string>
namespace NerfPeer60 {
using Key=std::array<uint8_t,16>;
using Bytes=std::array<uint8_t,64>;
inline uint64_t get(const uint8_t* p,unsigned n){uint64_t v=0;for(unsigned i=0;i<n;++i)v|=uint64_t(p[i])<<(8*i);return v;}
inline void put(uint8_t* p,uint64_t v,unsigned n){for(unsigned i=0;i<n;++i)p[i]=uint8_t(v>>(8*i));}
inline uint64_t rol(uint64_t x,unsigned n){return (x<<n)|(x>>(64-n));}
// SipHash-2-4, 128-bit shared key, 64-bit authentication tag.
inline uint64_t mac(const Key& k,const uint8_t* p,size_t n){
    uint64_t a=0x736f6d6570736575ULL^get(k.data(),8),b=0x646f72616e646f6dULL^get(k.data()+8,8);
    uint64_t c=0x6c7967656e657261ULL^get(k.data(),8),d=0x7465646279746573ULL^get(k.data()+8,8);
    auto round=[&](){a+=b;b=rol(b,13)^a;a=rol(a,32);c+=d;d=rol(d,16)^c;a+=d;d=rol(d,21)^a;c+=b;b=rol(b,17)^c;c=rol(c,32);};
    size_t i=0;for(;i+8<=n;i+=8){uint64_t m=get(p+i,8);d^=m;round();round();a^=m;}
    const uint64_t tail=(uint64_t(n&255)<<56)|get(p+i,unsigned(n-i));
    d^=tail;round();round();a^=tail;c^=255;round();round();round();round();return a^b^c^d;
}
inline bool parseKey(const std::string& s,Key& key){
    if(s.size()!=32)return false;
    auto hex=[](char c){if(c>='0'&&c<='9')return c-'0';if(c>='a'&&c<='f')return c-'a'+10;if(c>='A'&&c<='F')return c-'A'+10;return -1;};
    unsigned nonzero=0;for(unsigned i=0;i<16;++i){int a=hex(s[i*2]),b=hex(s[i*2+1]);if(a<0||b<0)return false;key[i]=uint8_t(a*16+b);nonzero|=key[i];}return nonzero!=0;
}
inline uint32_t hash(const std::string& s){uint32_t h=2166136261u;for(unsigned char c:s){if(c>='A'&&c<='Z')c+=32;h=(h^c)*16777619u;}return h?h:1;}
inline void putf(uint8_t* p,float f){uint32_t v;std::memcpy(&v,&f,4);put(p,v,4);}
inline float getf(const uint8_t* p){uint32_t v=uint32_t(get(p,4));float f;std::memcpy(&f,&v,4);return f;}
struct State{uint64_t nonce=0,echo=0;uint32_t seq=0,map=0,yaw=0,anim=0;float x=0,y=0,z=0,frame=0;bool visible=false;};
inline Bytes encode(const Key& key,const State& s){
    Bytes b{};b[0]='N';b[1]='V';b[2]='6';b[3]='0';
    put(b.data()+4,s.nonce,8);put(b.data()+12,s.echo,8);put(b.data()+20,s.seq,4);put(b.data()+24,s.map,4);
    putf(b.data()+28,s.x);putf(b.data()+32,s.y);putf(b.data()+36,s.z);put(b.data()+40,s.yaw,4);
    put(b.data()+44,s.anim,4);putf(b.data()+48,s.frame);b[52]=s.visible?1:0;
    put(b.data()+56,mac(key,b.data(),56),8);return b;
}
inline bool decode(const Key& key,const uint8_t* b,size_t n,State& out){
    if(n!=64 || b[0]!='N'||b[1]!='V'||b[2]!='6'||b[3]!='0'||b[52]>1||b[53]||b[54]||b[55])return false;
    if((mac(key,b,56)^get(b+56,8))!=0)return false;
    State s;s.nonce=get(b+4,8);s.echo=get(b+12,8);s.seq=uint32_t(get(b+20,4));s.map=uint32_t(get(b+24,4));
    s.x=getf(b+28);s.y=getf(b+32);s.z=getf(b+36);s.yaw=uint32_t(get(b+40,4));s.anim=uint32_t(get(b+44,4));s.frame=getf(b+48);s.visible=b[52]!=0;
    auto coord=[](float v){return std::isfinite(v)&&std::abs(v)<=131072.f;};
    if(!s.nonce||!s.seq||!coord(s.x)||!coord(s.y)||!coord(s.z)||s.yaw>65535||!std::isfinite(s.frame)||s.frame<-1.f||s.frame>2.f)return false;
    out=s;return true;
}
struct Gate {
    uint64_t local=0,remote=0;uint32_t last=0;bool connected=false;
    void reset(uint64_t nonce){local=nonce;remote=0;last=0;connected=false;}
    // Accept state only if peer proves knowledge of this session's nonce.
    bool observe(const State& s){
        if(!s.nonce||s.nonce==local)return false;
        if(remote && remote!=s.nonce)return false;
        if(!remote)remote=s.nonce;
        if(s.echo!=local||s.seq<=last)return false;
        last=s.seq;connected=true;return true;
    }
};
}
