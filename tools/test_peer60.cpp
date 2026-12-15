#include "peer60_wire.h"
#include <cassert>
#include <cstdio>
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
using namespace NerfPeer60;
int main(){
 Key k{};for(unsigned i=0;i<16;++i)k[i]=uint8_t(i);
 uint8_t sample[64]{};for(unsigned i=0;i<64;++i)sample[i]=uint8_t(i);
 assert(mac(k,sample,0)==0x726fdb47dd0e0e31ULL);
 assert(mac(k,sample,15)==0xa129ca6149be45e5ULL);
 State s;s.nonce=123;s.seq=1;s.map=hash("PM-Amateur.nrf");s.x=123.5f;s.y=-18.f;s.visible=true;
 auto b=encode(k,s);State d;assert(decode(k,b.data(),b.size(),d)&&d.x==s.x&&d.y==s.y);
 b[31]^=1;assert(!decode(k,b.data(),b.size(),d));b=encode(k,s);
 assert(!decode(k,b.data(),63,d));s.x=NAN;b=encode(k,s);assert(!decode(k,b.data(),64,d));s.x=1;
 Gate a,c;a.reset(101);c.reset(202);
 s.nonce=101;s.echo=0;assert(!c.observe(s));
 s.nonce=202;s.echo=101;assert(a.observe(s));assert(!a.observe(s));
 s.nonce=101;s.echo=202;s.seq=2;assert(c.observe(s));
 c.reset(303);assert(!c.observe(s));
 int h=socket(AF_INET,SOCK_DGRAM,0),j=socket(AF_INET,SOCK_DGRAM,0);assert(h>=0&&j>=0);
 sockaddr_in addr{};addr.sin_family=AF_INET;addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
 assert(bind(h,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))==0);socklen_t len=sizeof(addr);
 assert(getsockname(h,reinterpret_cast<sockaddr*>(&addr),&len)==0);
 timeval tv{1,0};assert(setsockopt(h,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof(tv))==0);
 b=encode(k,s);assert(sendto(j,b.data(),b.size(),0,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))==64);
 Bytes q{};assert(recv(h,q.data(),q.size(),0)==64);assert(decode(k,q.data(),q.size(),d));close(h);close(j);
 puts("B60 SipHash vectors, tamper/replay/NaN rejection, challenge gate and real UDP loopback passed");
}
