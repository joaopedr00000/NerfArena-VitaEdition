// POSIX harness for the exact Vita codec/mesh; not a gameplay server.
#include "b66_mesh.h"
#include <arpa/inet.h>
#include <sys/socket.h>
#include <unistd.h>
#include <fcntl.h>
#include <chrono>
#include <thread>
#include <iostream>
#include <fstream>
#include <string>
#include <cerrno>
using namespace NerfMesh66;
using Clock=std::chrono::steady_clock;
static uint64_t us(){return std::chrono::duration_cast<std::chrono::microseconds>(Clock::now().time_since_epoch()).count();}
int main(int argc,char** argv){
 if(argc!=2)return 1;
 std::ifstream f(argv[1]);uint32_t room;unsigned self,id,port;int mode;std::string ip;
 if(!(f>>room>>self>>mode)||!room||self<1||self>MaxPeers||mode< -1||mode>8)return 2;
 std::array<sockaddr_in,MaxPeers> addr{};uint8_t mask=0;
 while(f>>id>>ip>>port){
  if(id<1||id>MaxPeers||!port||port>65535||(mask&(1u<<(id-1))))return 2;
  auto& a=addr[id-1];a.sin_family=AF_INET;a.sin_port=htons(port);
  if(inet_pton(AF_INET,ip.c_str(),&a.sin_addr)!=1)return 2;
  mask|=uint8_t(1u<<(id-1));
 }
 if(!(mask&(1u<<(self-1))))return 2;
 int fd=socket(AF_INET,SOCK_DGRAM,0);
 if(fd<0||bind(fd,reinterpret_cast<sockaddr*>(&addr[self-1]),sizeof(sockaddr_in))<0||fcntl(fd,F_SETFL,O_NONBLOCK)<0)return 3;
 auto start=us(),report=start;uint32_t boot=uint32_t(start);if(!boot)boot=1;
 uint32_t seq=0;Mesh mesh(uint8_t(self),mask,room,start,mode);
 while(true){
  const auto t=us();std::array<uint8_t,PacketSize+1> data{};
  for(unsigned j=0;j<32;++j){
   sockaddr_in from{};socklen_t len=sizeof(from);
   auto n=recvfrom(fd,data.data(),data.size(),0,reinterpret_cast<sockaddr*>(&from),&len);
   if(n<0)break;
   Beat b;if(!decode(data.data(),size_t(n),b)||!(mask&(1u<<(b.id-1))))continue;
   if(from.sin_addr.s_addr!=addr[b.id-1].sin_addr.s_addr||from.sin_port!=addr[b.id-1].sin_port)continue;
   mesh.receive(b,t);
  }
  auto s=mesh.status(t);
  if(++seq==0)seq=1;
  auto p=encode({room,boot,seq,uint8_t(self),s.bots,s.host});
  for(unsigned i=0;i<MaxPeers;++i)if((mask&(1u<<i))&&i+1!=self)
   sendto(fd,p.data(),p.size(),0,reinterpret_cast<sockaddr*>(&addr[i]),sizeof(sockaddr_in));
  if(t-report>=1000000){
   std::cout<<"id="<<self<<" host_candidate="<<unsigned(s.host)<<" humans="<<unsigned(s.humans)<<" target_bots="<<unsigned(s.bots)<<" bot_owner_plan=";
   for(unsigned i=0;i<s.bots;++i)std::cout<<unsigned(s.owners[i])<<",";
   std::cout<<std::endl;report=t;
  }
  std::this_thread::sleep_until(Clock::time_point(std::chrono::microseconds(t+PeriodUs)));
 }
}
