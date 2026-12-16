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

// Interpret only explicit Unreal endpoints, never ordinary map filenames.
struct Endpoint { std::string host; int port=7777; };
inline bool endpoint(std::string raw,Endpoint& out){
    out=Endpoint{};
    auto first=raw.find_first_not_of(" \t");
    if(first==std::string::npos)return false;
    raw.erase(0,first);
    raw.erase(raw.find_last_not_of(" \t")+1);
    bool scheme=raw.rfind("unreal://",0)==0;
    if(scheme)raw.erase(0,9);
    raw=raw.substr(0,raw.find_first_of("?#/"));
    auto colon=raw.find(':');
    std::string host=raw.substr(0,colon);
    if(host.empty()||host.size()>253)return false;
    bool numeric=true;unsigned dots=0;
    for(unsigned char c:host){
        if(c=='.'){++dots;continue;}
        if(c<'0'||c>'9')numeric=false;
        if(!((c>='0'&&c<='9')||(c>='A'&&c<='Z')||(c>='a'&&c<='z')||c=='-'))return false;
    }
    if(!scheme&&colon==std::string::npos&&!(numeric&&dots==3))return false;
    if(numeric){
        unsigned groups=0,value=0,digits=0;
        for(char c:host+"."){
            if(c=='.'){if(!digits||value>255)return false;++groups;value=digits=0;}
            else{if(++digits>3)return false;value=value*10+unsigned(c-'0');}
        }
        if(groups!=4)return false;
    }
    int port=7777;
    if(colon!=std::string::npos){
        auto tail=raw.substr(colon+1);
        if(tail.empty()||tail.size()>5)return false;
        port=0;for(char c:tail){if(c<'0'||c>'9')return false;port=port*10+c-'0';}
        if(port<1||port>65535)return false;
    }
    out.host=host;out.port=port;return true;
}
inline bool listenOption(const std::string& raw){
    std::size_t pos=raw.find('?');
    while(pos!=std::string::npos){
        auto end=raw.find_first_of("?#/",pos+1);
        auto key=raw.substr(pos+1,end==std::string::npos?end:end-pos-1);
        for(char& c:key)if(c>='A'&&c<='Z')c=char(c-'A'+'a');
        if(key=="listen"||key.rfind("listen=",0)==0)return true;
        if(end==std::string::npos)break;
        pos=raw.find('?',end);
    }
    return false;
}
}
