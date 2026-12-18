#pragma once
#include <array>
#include <cstdint>
#include <cstddef>
#include <string>
namespace NerfLan67 {
constexpr uint16_t BeaconPort=17775, QueryPort=17776, LobbyPort=17777;
constexpr unsigned MaxMembers=8;
inline bool privateIP(uint32_t ip){
 return (ip>>24)==10||(ip>>20)==0xac1||(ip>>16)==0xc0a8;
}
struct Subnet {
 uint32_t local=0,mask=0;
 bool valid()const{
  const uint32_t host=~mask;
  // Fail closed for invalid/noncontiguous masks or enormous networks.
  return privateIP(local)&&mask>=0xffff0000u&&host>=3&&(host&(host+1))==0&&
         (local&host)!=0&&(local&host)!=host;
 }
 uint32_t broadcast()const{return local|~mask;}
 bool allows(uint32_t ip)const{
  return valid()&&privateIP(ip)&&ip!=local&&(ip&mask)==(local&mask)&&
         (ip&~mask)!=0&&ip!=broadcast();
 }
};
constexpr unsigned WireSize=20;
using Packet=std::array<uint8_t,WireSize>;
enum Kind:uint8_t {Join=1,Challenge=2,Confirm=3,Accepted=4,Heartbeat=5,Leave=6,Full=7};
struct Message {Kind kind;uint32_t client,token;};
inline void put(Packet& p,unsigned off,uint32_t v){for(unsigned i=0;i<4;++i)p[off+i]=uint8_t(v>>(8*i));}
inline uint32_t get(const uint8_t* p,unsigned off){uint32_t v=0;for(unsigned i=0;i<4;++i)v|=uint32_t(p[off+i])<<(8*i);return v;}
inline Packet encode(Message m){Packet p{};p[0]='N';p[1]='V';p[2]='6';p[3]='7';p[4]=1;p[5]=m.kind;put(p,8,m.client);put(p,12,m.token);return p;}
inline bool decode(const uint8_t* p,size_t n,Message& m){
 if(!p||n!=WireSize||p[0]!='N'||p[1]!='V'||p[2]!='6'||p[3]!='7'||p[4]!=1||p[5]<Join||p[5]>Full||p[6]||p[7]||get(p,16))return false;
 m={Kind(p[5]),get(p,8),get(p,12)};return m.client!=0;
}
// Pure, fixed-size membership table. A join requires return of a fresh,
// endpoint-bound challenge; it does not authenticate identity.
class Lobby {
 struct Member {uint32_t ip=0,client=0,token=0;uint16_t port=0;uint64_t seen=0;bool active=false;};
 std::array<Member,MaxMembers-1> slots{};
 uint32_t serial;
public:
 explicit Lobby(uint32_t seed):serial(seed?seed:1){}
 void expire(uint64_t now){for(auto& m:slots)if(m.client&&now-m.seen>(m.active?3000000u:1000000u))m={};}
 unsigned count()const{unsigned n=1;for(auto& m:slots)n+=m.active;return n;}
 bool process(uint32_t ip,uint16_t port,Message in,uint64_t now,Message& out){
  expire(now);Member* found=nullptr;Member* free=nullptr;
  for(auto& m:slots){if(m.client&&m.ip==ip&&m.port==port&&m.client==in.client)found=&m;else if(!m.client&&!free)free=&m;}
  if(in.kind==Join&&in.token==0){
   if(found&&found->active){out={Accepted,in.client,found->token};return true;}
   if(!found){if(!free){out={Full,in.client,0};return true;}found=free;
    // Nonce is not encryption or an identity credential.
    serial=serial*1664525u+1013904223u;uint32_t token=serial^ip^(uint32_t(port)<<16)^in.client;if(!token)token=1;
    *found={ip,in.client,token,port,now,false};
   }
   out={Challenge,in.client,found->token};return true;
  }
  if(!found||!in.token||found->token!=in.token)return false;
  if(in.kind==Leave){*found={};return false;}
  if(in.kind==Confirm){found->active=true;found->seen=now;out={Accepted,in.client,in.token};return true;}
  if(in.kind==Heartbeat&&found->active){found->seen=now;out={Accepted,in.client,in.token};return true;}
  return false;
 }
};
inline std::string status(unsigned members){
 // Never publish system hostname, IP address, username, MAC, map paths or keys.
 return "\\gamename\\nerfarena\\gamever\\300\\minnetver\\300\\hostname\\Nerf Vita [LAN lobby only]\\hostport\\17777\\mapname\\LAN Lobby\\gametype\\Lobby\\numplayers\\"+
  std::to_string(members)+"\\maxplayers\\8\\password\\False\\queryid\\1.1\\final\\";
}
inline bool query(const std::string& s){
 return s=="\\status\\"||s=="\\info\\"||s=="\\basic\\"||s=="\\rules\\"||s=="\\players\\"||s=="\\echo\\"||
        s=="\\status\\final\\"||s=="\\info\\final\\"||s=="\\basic\\info\\rules\\players\\";
}
}
