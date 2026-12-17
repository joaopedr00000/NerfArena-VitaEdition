#include "b65_wire.h"
#include <cassert>
#include <cstdio>
using namespace NerfWire65;
int main(){
    for(uint32_t max=1;max<=1024;++max)for(uint32_t v=0;v<max;++v){
        Writer w;assert(w.bounded(v,max));assert(w.finish());
        Reader r(w.bytes.data(),w.size());uint32_t result=0;
        assert(r.ok&&r.bounded(max,result)&&result==v&&r.pos==r.bits);
        bool extra=false;assert(!r.bit(extra));
    }
    Writer w;assert(w.bounded(0xffffffffu-1,0xffffffffu));assert(w.finish());
    Reader r(w.bytes.data(),w.size());uint32_t out=0;
    assert(r.bounded(0xffffffffu,out)&&out==0xfffffffeu);
    Writer full;for(unsigned i=0;i<MaxPacket*8;++i)assert(full.bit(false));
    assert(!full.finish());assert(!full.ok);
    Writer bad;assert(!bad.bounded(2,2));assert(!bad.finish());
    uint8_t zero=0;assert(!Reader(&zero,1).ok);assert(!Reader(nullptr,1).ok);
    assert(!Reader(&zero,MaxPacket+1).ok);
    assert(labAddress(0x0a000001));assert(labAddress(0xac1fffff));
    assert(labAddress(0xc0a80101));assert(!labAddress(0xac200001));
    assert(!labAddress(0x08080808));assert(!labAddress(0x7f000001));
    uint8_t b[]={0,15,255};assert(hex(b,3)=="000fff");
    Endpoint e;
    assert(endpoint("192.168.1.4",e)&&e.host=="192.168.1.4"&&e.port==4444);
    assert(endpoint("unreal://192.168.1.4:7778/PM-Amateur.nrf",e)&&e.port==7778);
    assert(endpoint("lan-server:7777?Name=Player1",e)&&e.host=="lan-server");
    assert(!endpoint("PM-Amateur.nrf?Game=NerfI.DeathMatchGame",e));
    assert(!endpoint("192.168.1.999",e));assert(!endpoint("192.168.1.4:65536",e));
    assert(!endpoint("192.168.1.4:0",e));assert(!endpoint("192.168.1.4:abc",e));
    assert(listenOption("PM-Amateur.nrf?Game=NerfI.DeathMatchGame?Difficulty=1?GameSpeed=1.000000?Listen"));
    assert(listenOption("Map?LISTEN?Name=Test"));
    assert(!listenOption("Map?Name=Listen"));assert(!listenOption("Map?Listening=1"));
    puts("B65 bounded bit archive, truncation, private endpoint and hex tests passed");
}
