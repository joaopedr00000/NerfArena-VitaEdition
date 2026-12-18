// End-to-end wire exchange using real localhost datagrams, same lobby core.
#include "b67_wire.h"
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
#include <cassert>
#include <iostream>
using namespace NerfLan67;
int main(){
 int host=socket(AF_INET,SOCK_DGRAM,0),client=socket(AF_INET,SOCK_DGRAM,0);
 assert(host>=0&&client>=0);
 timeval timeout{1,0};assert(setsockopt(host,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof(timeout))==0);
 assert(setsockopt(client,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof(timeout))==0);
 sockaddr_in dest{};dest.sin_family=AF_INET;dest.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
 assert(bind(host,reinterpret_cast<sockaddr*>(&dest),sizeof(dest))==0);
 socklen_t len=sizeof(dest);assert(getsockname(host,reinterpret_cast<sockaddr*>(&dest),&len)==0);
 Lobby lobby(42);uint32_t token=0;
 for(auto kind:{Join,Confirm,Heartbeat,Leave}){
  auto packet=encode({kind,100,token});
  assert(sendto(client,packet.data(),packet.size(),0,reinterpret_cast<sockaddr*>(&dest),sizeof(dest))==WireSize);
  sockaddr_in source{};len=sizeof(source);
  Packet received{};assert(recvfrom(host,received.data(),received.size(),0,reinterpret_cast<sockaddr*>(&source),&len)==WireSize);
  Message in{},out{};assert(decode(received.data(),received.size(),in));
  bool reply=lobby.process(ntohl(source.sin_addr.s_addr),ntohs(source.sin_port),in,1+unsigned(kind)*10,out);
  if(kind==Leave){assert(!reply&&lobby.count()==1);break;}
  assert(reply);packet=encode(out);
  assert(sendto(host,packet.data(),packet.size(),0,reinterpret_cast<sockaddr*>(&source),sizeof(source))==WireSize);
  assert(recv(client,received.data(),received.size(),0)==WireSize);
  assert(decode(received.data(),received.size(),out)&&out.client==100);
  if(kind==Join){assert(out.kind==Challenge&&lobby.count()==1);token=out.token;}
  else{assert(out.kind==Accepted&&lobby.count()==2);}
 }
 close(client);close(host);std::cout<<"B67 actual UDP challenge/confirm/heartbeat/leave passed\n";
}
