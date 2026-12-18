#pragma once
#include "pc61_net.h"
#include "b67_wire.h"
#include "b66_mesh.h"
#include <psp2/net/netctl.h>
#include <atomic>
#include <thread>

namespace NerfLan67 {
inline bool localSubnet(Subnet& sub){
 using namespace NerfPC61;
 if(!init())return false;
 static const int ctlInit=sceNetCtlInit(); (void)ctlInit; // never terminate shared state
 SceNetCtlInfo info{};SceNetInAddr a{},m{};
 if(sceNetCtlInetGetInfo(SCE_NETCTL_INFO_GET_IP_ADDRESS,&info)<0||
    sceNetInetPton(SCE_NET_AF_INET,info.ip_address,&a)!=1||
    sceNetCtlInetGetInfo(SCE_NETCTL_INFO_GET_NETMASK,&info)<0||
    sceNetInetPton(SCE_NET_AF_INET,info.netmask,&m)!=1)return false;
 sub={sceNetNtohl(a.s_addr),sceNetNtohl(m.s_addr)};return sub.valid();
}
inline bool broadcastTarget(int fd,SceNetSockaddrIn& target){
 Subnet local;if(!localSubnet(local))return false;
 int yes=1;
 if(sceNetSetsockopt(fd,SCE_NET_SOL_SOCKET,SCE_NET_SO_BROADCAST,&yes,sizeof(yes))<0)return false;
 target=NerfPC61::address(sceNetHtonl(local.broadcast()),sceNetHtons(BeaconPort));return true;
}
class Session {
 std::atomic<bool> cancel{false};
 std::thread worker;
 std::atomic<int> mode{0}; // 0 hidden, 1 visible host, 2 joining
 std::atomic<int> statusCode{0}; // 0 idle, 1 active, 2 accepted, 3 failure
 static void log(const std::string& s){NerfSessionLog::Write("LAN67",s,true);}
 struct Socket {int fd=-1;~Socket(){if(fd>=0)sceNetSocketClose(fd);}};
 static bool openSocket(Socket& s,uint32_t ip,uint16_t port){
  using namespace NerfPC61;
  s.fd=open(SCE_NET_SOCK_DGRAM);if(s.fd<0)return false;
  auto a=address(sceNetHtonl(ip),sceNetHtons(port));
  return sceNetBind(s.fd,sa(a),sizeof(a))==0;
 }
 static bool same(const Subnet& a,const Subnet& b){return a.local==b.local&&a.mask==b.mask;}
 static int read(Socket& s,std::array<uint8_t,256>& buf,SceNetSockaddrIn& from){
  unsigned len=sizeof(from);int got=sceNetRecvfrom(s.fd,buf.data(),buf.size(),0,NerfPC61::sa(from),&len);
  if(len!=sizeof(from)||from.sin_family!=SCE_NET_AF_INET||got>=int(buf.size()))return -1;
  return got;
 }
 static void send(Socket& s,const SceNetSockaddrIn& to,const void* p,unsigned n){
  sceNetSendto(s.fd,p,n,0,NerfPC61::sa(to),sizeof(to));
 }
 void host(){
  using namespace NerfPC61;
  Subnet local;if(!localSubnet(local)){log("hidden: private LAN unavailable");statusCode=3;return;}
  Socket beacon,querySock,lobbySock;
  if(!openSocket(beacon,0,BeaconPort)||!openSocket(querySock,local.local,QueryPort)||!openSocket(lobbySock,local.local,LobbyPort)){
   log("hidden: LAN port bind failed");statusCode=3;return;
  }
  Lobby lobby{static_cast<uint32_t>(sceKernelGetSystemTimeWide())};uint64_t report=now(),verify=report,window=report;
  unsigned replies=0,prior=0;
  statusCode=1;log("visible on private LAN only; no game replication; no IP in logs");
  while(!cancel.load()){
   auto t=now();if(t-window>=1000000){window=t;replies=0;}
   // Do not continue after a Wi-Fi network change.
   if(t-verify>=1000000){Subnet current;if(!localSubnet(current)||!same(local,current)){log("hidden: network changed");break;}verify=t;}
   for(unsigned k=0;k<3;++k){
    Socket& sock=k==0?beacon:k==1?querySock:lobbySock;
    for(unsigned i=0;i<12;++i){
     std::array<uint8_t,256> buf{};SceNetSockaddrIn from{};int n=read(sock,buf,from);if(n<=0)break;
     uint32_t ip=sceNetNtohl(from.sin_addr.s_addr);
     if(!local.allows(ip)||!from.sin_port||replies>=40)continue;
     if(k==0){
      const std::string req(reinterpret_cast<char*>(buf.data()),size_t(n));
      if(req=="REPORTQUERY"||req=="REPORTQUERY\r\n"){
       static const std::string answer="nerfarena 17776";
       send(sock,from,answer.data(),answer.size());++replies;
      }
     }else if(k==1){
      const std::string req(reinterpret_cast<char*>(buf.data()),size_t(n));
      if(query(req)){auto answer=status(lobby.count());send(sock,from,answer.data(),answer.size());++replies;}
     }else{
      Message in{},out{};if(decode(buf.data(),size_t(n),in)&&lobby.process(ip,sceNetNtohs(from.sin_port),in,t,out)){
       auto p=encode(out);send(sock,from,p.data(),p.size());++replies;
      }
     }
    }
   }
   lobby.expire(t);
   if(t-report>=1000000){
    unsigned count=lobby.count();
    if(count!=prior){log("lobby_members="+std::to_string(count)+" planned_bots="+std::to_string(NerfMesh66::botTarget(count,-1))+" (not in-game players)");prior=count;}
    report=t;
   }
   sceKernelDelayThread(33333);
  }
  statusCode=0;log("hidden");
 }
 void join(std::string target){
  using namespace NerfPC61;
  Subnet local;SceNetInAddr ip{};
  if(!localSubnet(local)||sceNetInetPton(SCE_NET_AF_INET,target.c_str(),&ip)!=1||!local.allows(sceNetNtohl(ip.s_addr))){
   statusCode=3;log("join rejected: not a private same-subnet IPv4 endpoint");return;
  }
  Socket s;if(!openSocket(s,local.local,0)){statusCode=3;log("join socket failure");return;}
  auto addr=address(ip.s_addr,sceNetHtons(LobbyPort));uint32_t client=uint32_t(sceKernelGetSystemTimeWide());if(!client)client=1;
  uint32_t token=0;uint64_t start=now(),last=start,next=start,verify=start;bool accepted=false;
  while(!cancel.load()){
   auto t=now();
   if(t-verify>=1000000){Subnet current;if(!localSubnet(current)||!same(local,current))break;verify=t;}
   if(t-last>5000000)break;
   if(t>=next){
    auto p=encode({accepted?Heartbeat:token?Confirm:Join,client,token});send(s,addr,p.data(),p.size());next=t+500000;
   }
   for(unsigned i=0;i<12;++i){
    std::array<uint8_t,256> buf{};SceNetSockaddrIn from{};int n=read(s,buf,from);if(n<=0)break;
    if(from.sin_addr.s_addr!=addr.sin_addr.s_addr||from.sin_port!=addr.sin_port)continue;
    Message m{};if(!decode(buf.data(),size_t(n),m)||m.client!=client)continue;
    if(m.kind==Challenge&&!accepted&&m.token){token=m.token;next=t;}
    if(m.kind==Accepted&&token&&m.token==token){last=t;if(!accepted){accepted=true;statusCode=2;log("LAN lobby joined; gameplay replication unavailable");}}
    if(m.kind==Full&&!accepted){statusCode=3;log("LAN lobby full");return;}
   }
   sceKernelDelayThread(33333);
  }
  if(accepted){auto p=encode({Leave,client,token});send(s,addr,p.data(),p.size());}
  statusCode=cancel.load()?0:3;log(accepted?"LAN lobby disconnected":"LAN lobby connection timed out");
 }
public:
 ~Session(){stop();}
 void stop(){cancel=true;if(worker.joinable())worker.join();mode=0;statusCode=0;}
 void startHost(){
  if(mode==1&&statusCode==1)return;
  stop();cancel=false;mode=1;
  try{worker=std::thread([this](){try{host();}catch(...){statusCode=3;log("host worker failed");}});}
  catch(...){mode=0;statusCode=3;}
 }
 void startJoin(const std::string& ip){
  stop();cancel=false;mode=2;
  try{worker=std::thread([this,ip](){try{join(ip);}catch(...){statusCode=3;log("join worker failed");}});}
  catch(...){mode=0;statusCode=3;}
 }
 int state()const{return statusCode.load();}
 bool hosting()const{return mode==1;}
};
inline Session session;
}
