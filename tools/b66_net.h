#pragma once
#include "pc61_net.h"
#include "b65_wire.h"
#include "b66_mesh.h"
#include <atomic>
#include <fstream>
#include <sstream>
#include <thread>

namespace NerfP2P66 {
class Lab {
 std::atomic<bool> cancel{false};
 std::thread worker;
 struct Socket {int fd=-1;~Socket(){if(fd>=0)sceNetSocketClose(fd);}};
 struct Config {
  unsigned id=0;uint32_t room=0;int mode=-1;uint8_t mask=0;
  std::array<SceNetSockaddrIn,NerfMesh66::MaxPeers> addr{};
 };
 static void log(const std::string& msg){NerfSessionLog::Write("P2P66",msg,true);}
 static bool config(std::istream& in,Config& c){
  using namespace NerfPC61;
  if(!(in>>c.room>>c.id>>c.mode)||!c.room||c.id<1||c.id>NerfMesh66::MaxPeers||c.mode< -1||c.mode>8)return false;
  unsigned id,port;std::string ip;
  while(in>>id){
   if(!(in>>ip>>port)||id<1||id>NerfMesh66::MaxPeers||!port||port>65535||(c.mask&(1u<<(id-1))))return false;
   SceNetInAddr v{};
   if(sceNetInetPton(SCE_NET_AF_INET,ip.c_str(),&v)!=1||!NerfWire65::labAddress(sceNetNtohl(v.s_addr)))return false;
   auto a=address(v.s_addr,sceNetHtons(uint16_t(port)));
   for(unsigned i=0;i<NerfMesh66::MaxPeers;++i)
    if((c.mask&(1u<<i))&&a.sin_addr.s_addr==c.addr[i].sin_addr.s_addr&&a.sin_port==c.addr[i].sin_port)return false;
   c.addr[id-1]=a;c.mask|=uint8_t(1u<<(id-1));
  }
  return in.eof()&&(c.mask&(1u<<(c.id-1)));
 }
 void run(){
  using namespace NerfPC61;
  using namespace NerfMesh66;
  if(!init()){log("network init failed");return;}
  Config c;std::ifstream file("ux0:data/nerfvita/b66-lab.txt");
  if(!config(file,c)){log("invalid roster (private IPv4 only)");return;}
  Socket s{open(SCE_NET_SOCK_DGRAM)};
  if(s.fd<0||bind(s.fd,sceNetNtohs(c.addr[c.id-1].sin_port),false)<0){log("socket/bind failed");return;}
  uint64_t start=now(),next=start,report=start;
  uint32_t boot=uint32_t(sceKernelGetSystemTimeWide())^sceNetNtohl(c.addr[c.id-1].sin_addr.s_addr);if(!boot)boot=1;
  uint32_t seq=0;Mesh mesh(uint8_t(c.id),c.mask,c.room,start,c.mode);
  unsigned rx=0,tx=0,errors=0,ticks=0;uint64_t active=0,peak=0;
  log("LAN heartbeat lab started; no gameplay replication");
  while(!cancel.load()){
   uint64_t t=now();
   if(t<next){sceKernelDelayThread(unsigned(std::min<uint64_t>(next-t,PeriodUs)));continue;}
   next=t+PeriodUs;
   std::array<uint8_t,PacketSize+1> buf{};
   // Bound receive and send work each cycle, even during packet floods.
   for(unsigned i=0;i<32;++i){
    SceNetSockaddrIn from{};unsigned len=sizeof(from);
    int n=sceNetRecvfrom(s.fd,buf.data(),buf.size(),0,sa(from),&len);
    if(n<0){if(!pending(n))++errors;break;}
    Beat b;
    if(!decode(buf.data(),size_t(n),b)||!(c.mask&(1u<<(b.id-1))))continue;
    auto& expected=c.addr[b.id-1];
    if(from.sin_addr.s_addr!=expected.sin_addr.s_addr||from.sin_port!=expected.sin_port)continue;
    if(mesh.receive(b,t))++rx;
   }
   auto st=mesh.status(t);
   if(++seq==0)seq=1;
   auto p=encode({c.room,boot,seq,uint8_t(c.id),st.bots,st.host});
   for(unsigned i=0;i<MaxPeers;++i)if((c.mask&(1u<<i))&&i+1!=c.id){
    int n=sceNetSendto(s.fd,p.data(),p.size(),0,sa(c.addr[i]),sizeof(c.addr[i]));
    if(n==int(p.size()))++tx;else ++errors;
   }
   uint64_t cost=now()-t;active+=cost;peak=std::max(peak,cost);++ticks;
   if(t-report>=1000000){
    std::string owners;
    for(unsigned i=0;i<st.bots;++i)owners+=std::to_string(st.owners[i])+",";
    log("id="+std::to_string(c.id)+" host_candidate="+std::to_string(st.host)+" humans="+std::to_string(st.humans)+
        " target_bots="+std::to_string(st.bots)+" bot_owner_plan="+owners+" rx="+std::to_string(rx)+" tx="+std::to_string(tx)+
        " errors="+std::to_string(errors)+" tick_us_avg="+std::to_string(active/std::max(1u,ticks))+
        " tick_us_peak="+std::to_string(peak)+" ticks="+std::to_string(ticks));
    report=t;rx=tx=errors=ticks=0;active=peak=0;
   }
  }
  log("LAN heartbeat lab stopped");
 }
public:
 ~Lab(){stop();}
 void start(){
  // No sockets, extra threads or configuration changes in ordinary play.
  std::ifstream file("ux0:data/nerfvita/b66-lab.txt");
  if(!file||worker.joinable())return;
  cancel.store(false);
  try{worker=std::thread([this](){try{run();}catch(...){log("worker exception");}});}
  catch(...){log("worker start failed");}
 }
 void stop(){cancel.store(true);if(worker.joinable())worker.join();}
};
inline Lab lab;
}
