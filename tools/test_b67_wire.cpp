#include "b67_wire.h"
#include <cassert>
#include <iostream>
using namespace NerfLan67;
int main(){
 Subnet s{0xc0a80114,0xffffff00};assert(s.valid()&&s.broadcast()==0xc0a801ff);
 assert(s.allows(0xc0a80110)&&!s.allows(0xc0a80210)&&!s.allows(0x08080808)&&!s.allows(s.local)&&!s.allows(s.broadcast()));
 assert((!Subnet{0xc0a80114,0xff00ff00}.valid()));assert((!Subnet{0x08080808,0xffffff00}.valid()));
 Lobby l(42);Message out{},m{Join,123,0};assert(l.count()==1);
 auto p=encode(m);Message input{};assert(decode(p.data(),p.size(),input)&&input.client==123);
 assert(!decode(p.data(),p.size()-1,input));
 assert(l.process(0xc0a80110,1234,m,10,out)&&out.kind==Challenge&&l.count()==1);
 uint32_t token=out.token;
 assert(!l.process(0xc0a80111,1234,{Confirm,123,token},20,out));
 assert(!l.process(0xc0a80110,1234,{Confirm,123,token+1},20,out));
 assert(l.process(0xc0a80110,1234,{Confirm,123,token},20,out)&&out.kind==Accepted&&l.count()==2);
 assert(l.process(0xc0a80110,1234,{Heartbeat,123,token},100,out));
 l.expire(3000200);assert(l.count()==1);
 for(uint32_t i=1;i<=7;++i){
  assert(l.process(0xc0a80110,1000+i,{Join,i,0},4000000+i*100,out)&&out.kind==Challenge);
  assert(l.process(0xc0a80110,1000+i,{Confirm,i,out.token},4000010+i*100,out));
 }
 assert(l.count()==8&&l.process(0xc0a80110,3333,{Join,9,0},4001000,out)&&out.kind==Full);
 auto st=status(l.count());assert(st.find("LAN lobby only")!=std::string::npos&&st.find("hostname")!=std::string::npos&&st.find("192.168")==std::string::npos);
 assert(query("\\status\\")&&!query("malformed"));
 std::cout<<"B67 subnet, codec, two-way join, capacity, expiry, privacy tests passed\n";
}
