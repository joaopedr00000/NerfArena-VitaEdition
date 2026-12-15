#include "Precomp.h"
#include "UUdpLink.h"
#include "VM/ScriptCall.h"
#include "Packages/Core/UFunction.h"
#include "pc61_net.h"
using namespace NerfPC61;
UUdpLink::UUdpLink(NameString name,UClass* base,ObjectFlags flags):UInternetLink(name,base,flags){}
UUdpLink::~UUdpLink(){if(handle>=0)sceNetSocketClose(handle);}
int UUdpLink::BindPort(int port,bool next){
 if(handle<0)handle=NerfPC61::open(SCE_NET_SOCK_DGRAM);if(handle<0)return 0;
 int p=NerfPC61::bind(handle,port,next);if(p<0)return 0;LocalIP.Port=p;Port()=p;return p;
}
void UUdpLink::Tick(float elapsed){
 UInternetLink::Tick(elapsed);if(handle<0||bDeleteMe()||ReceiveMode()!=RMODE_Event||LinkMode()==MODE_Binary)return;
 for(int i=0;i<8;++i){
  IpAddr addr{};std::string s;int n=ReadText(addr,s);if(n<=0)break;
  const NameString event(LinkMode()==MODE_Line?"ReceivedLine":"ReceivedText");
  UFunction* f=FindEventFunction(this,event);
  if(f){UStructProperty prop({},nullptr,ObjectFlags::NoFlags);prop.Struct=UObject::Cast<UStructProperty>(f->Properties[0])->Struct;
   CallEvent(this,event,{ExpressionValue::Variable(&addr,&prop),ExpressionValue::StringValue(s)});}
  if(bDeleteMe())break;
 }
}
int UUdpLink::ReadText(IpAddr& addr,std::string& s){
 s.clear();if(handle<0)return 0;char b[4096];SceNetSockaddrIn a{};unsigned len=sizeof(a);
 int n=sceNetRecvfrom(handle,b,sizeof(b),0,sa(a),&len);if(n<=0)return 0;
 if(len!=sizeof(a)||a.sin_family!=SCE_NET_AF_INET||n>=int(sizeof(b)))return 0;
 addr.Addr=a.sin_addr.s_addr;addr.Port=sceNetNtohs(a.sin_port);s.assign(b,size_t(n));while(!s.empty()&&s.back()=='\0')s.pop_back();
 return int(s.size());
}
bool UUdpLink::SendText(const IpAddr& addr,const std::string& s){
 if(s.empty()||s.size()>4094||addr.Port<=0||addr.Port>65535)return false;if(handle<0&&BindPort(0,false)==0)return false;
 auto a=address(addr.Addr,sceNetHtons(uint16_t(addr.Port)));std::string msg=s;if(LinkMode()==MODE_Line)msg+="\r\n";
 return sceNetSendto(handle,msg.data(),unsigned(msg.size()),0,sa(a),sizeof(a))==int(msg.size());
}
int UUdpLink::ReadBinary(IpAddr&,int,uint8_t&){return 0;}
bool UUdpLink::SendBinary(const IpAddr&,int,uint8_t){return false;}
