#pragma once
#include <array>
#include <algorithm>
#include <cstdint>
#include <cstddef>

namespace NerfMesh66 {
constexpr unsigned MaxPeers=8, PacketSize=24;
constexpr uint64_t PeriodUs=33333, TimeoutUs=1800000, WarmupUs=2000000;
using Packet=std::array<uint8_t,PacketSize>;
struct Beat {
 uint32_t room=0, boot=0, seq=0;
 uint8_t id=0, bots=0, host=0;
};
inline void put(Packet& p,unsigned off,uint32_t v){
 for(unsigned i=0;i<4;++i)p[off+i]=uint8_t(v>>(i*8));
}
inline uint32_t get(const uint8_t* p,unsigned off){
 uint32_t v=0;for(unsigned i=0;i<4;++i)v|=uint32_t(p[off+i])<<(i*8);return v;
}
inline Packet encode(Beat b){
 Packet p{};p[0]='N';p[1]='V';p[2]='6';p[3]='6';p[4]=1;p[5]=b.id;p[6]=b.bots;p[7]=b.host;
 put(p,8,b.room);put(p,12,b.boot);put(p,16,b.seq);return p;
}
inline bool decode(const uint8_t* p,size_t n,Beat& b){
 if(!p||n!=PacketSize||p[0]!='N'||p[1]!='V'||p[2]!='6'||p[3]!='6'||p[4]!=1||
    !p[5]||p[5]>MaxPeers||p[6]>MaxPeers||p[7]>MaxPeers||get(p,20)!=0)return false;
 b={get(p,8),get(p,12),get(p,16),p[5],p[6],p[7]};
 return b.room&&b.boot&&b.seq;
}
inline unsigned botTarget(unsigned humans,int mode,unsigned slots=MaxPeers){
 humans=std::min(humans,slots);
 unsigned desired=mode<0?(humans<4?4-humans:0):unsigned(mode);
 return std::min(desired,slots-humans);
}
struct Status {
 uint8_t host=0, humans=0, bots=0, mask=0;
 std::array<uint8_t,MaxPeers> owners{};
};
class Mesh {
 struct Peer {uint64_t seen=0;uint32_t boot=0,seq=0;};
 std::array<Peer,MaxPeers> peers{};
 uint8_t self, roster;
 uint32_t room;
 uint64_t started;
 int mode;
public:
 Mesh(uint8_t id,uint8_t mask,uint32_t r,uint64_t now,int botMode):
 self(id),roster(mask),room(r),started(now),mode(botMode){}
 bool receive(const Beat& b,uint64_t now){
  if(b.room!=room||b.id==self||!b.id||b.id>MaxPeers||!(roster&(1u<<(b.id-1)))||!b.boot||!b.seq)return false;
  auto& p=peers[b.id-1];
  // Do not accept a competing boot epoch while the old one is alive.
  if(p.boot && now-p.seen<TimeoutUs){
   if(p.boot!=b.boot||b.seq<=p.seq)return false;
  }
  p={now,b.boot,b.seq};return true;
 }
 Status status(uint64_t now)const{
  Status s;
  for(unsigned i=0;i<MaxPeers;++i){
   if(!(roster&(1u<<i)))continue;
   const auto& p=peers[i];
   if(i+1==self||(p.boot&&now-p.seen<TimeoutUs)){
    s.mask|=uint8_t(1u<<i);
    ++s.humans;
    if(!s.host)s.host=uint8_t(i+1);
   }
  }
  // This is a local election *candidate*, not consensus or game authority.
  if(now-started<WarmupUs)s.host=0;
  s.bots=uint8_t(botTarget(s.humans,mode));
  if(s.humans){
   unsigned index=0;
   for(unsigned j=0;j<s.bots;++j){
    for(unsigned i=0;i<MaxPeers;++i){
     if(!(s.mask&(1u<<i)))continue;
     if(index++%s.humans==j%s.humans){s.owners[j]=uint8_t(i+1);break;}
    }
    index=0;
   }
  }
  return s;
 }
};
}
