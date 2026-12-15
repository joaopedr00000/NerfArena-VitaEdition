#include "Precomp.h"
#include "UTcpLink.h"
#include "VM/ScriptCall.h"
#include "pc61_net.h"
#include "pc61_framing.h"
using namespace NerfPC61;
UTcpLink::UTcpLink(NameString name,UClass* base,ObjectFlags flags):UInternetLink(name,base,flags){}
UTcpLink::~UTcpLink(){if(handle>=0)sceNetSocketClose(handle);}
int UTcpLink::BindPort(int port,bool next){
 if(handle<0)handle=NerfPC61::open(SCE_NET_SOCK_STREAM);
 if(handle<0)return 0;
 int p=NerfPC61::bind(handle,port,next);if(p<0)return 0;
 LocalIP.Port=p;Port()=p;LinkState()=1;return p;
}
bool UTcpLink::Listen(){return false;}
bool UTcpLink::Open(const IpAddr& addr){
 if(phase61!=0||addr.Port<=0||addr.Port>65535)return false;
 if(handle<0)handle=NerfPC61::open(SCE_NET_SOCK_STREAM);if(handle<0)return false;
 auto a=address(addr.Addr,sceNetHtons(uint16_t(addr.Port)));int r=sceNetConnect(handle,sa(a),sizeof(a));
 if(r<0&&!pending(r)){LastError=r;Close();return false;}
 RemoteAddr()=addr;phase61=r==0?2:1;LinkState()=3;opened61=false;deadline61=now()+20000000ULL;
 NerfSessionLog::Write("PC61","TCP connecting "+IpAddrToString(addr),true);return true;
}
bool UTcpLink::Close(){
 if(handle>=0)sceNetSocketClose(handle);handle=-1;phase61=0;opened61=false;rx61.clear();tx61.clear();DataPending()=0;LinkState()=0;return true;
}
bool UTcpLink::IsConnected(){return phase61==2;}
void UTcpLink::Tick(float elapsed){
 UInternetLink::Tick(elapsed);if(bDeleteMe()||handle<0)return;
 if(phase61==1){
  SceNetSockaddrIn a{};unsigned len=sizeof(a);int r=sceNetGetpeername(handle,sa(a),&len);
  if(r==0)phase61=2;
  else{int err=0;unsigned n=sizeof(err);sceNetGetsockopt(handle,SCE_NET_SOL_SOCKET,SCE_NET_SO_ERROR,&err,&n);
    if((err&&!pending(err))||now()>deadline61){LastError=err;Close();CallEvent(this,NameString("Closed"));return;}}
 }
 if(phase61!=2)return;
 if(!opened61){opened61=true;LinkState()=4;CallEvent(this,NameString("Opened"));if(handle<0||bDeleteMe())return;}
 if(!tx61.empty()){
  int n=sceNetSend(handle,tx61.data(),unsigned(std::min<size_t>(tx61.size(),4096)),0);
  if(n>0)tx61.erase(0,size_t(n));else if(n<0&&!pending(n)){LastError=n;Close();CallEvent(this,NameString("Closed"));return;}
 }
 bool ended=false;char b[4096];
 for(int i=0;i<4;++i){int n=sceNetRecv(handle,b,sizeof(b),0);if(n>0){if(!append(rx61,b,size_t(n))){ended=true;break;}}else{if(n==0||(n<0&&!pending(n)))ended=true;break;}}
 DataPending()=int(rx61.size());
 if(ReceiveMode()==RMODE_Event&&LinkMode()!=MODE_Binary){
  for(int i=0;i<16&&!rx61.empty();++i){std::string s;
   if(LinkMode()==MODE_Line){if(!takeLine(rx61,s)){if(!ended)break;s=takeText(rx61,rx61.size());}}
   else s=takeText(rx61,4096);
   DataPending()=int(rx61.size());CallEvent(this,NameString(LinkMode()==MODE_Line?"ReceivedLine":"ReceivedText"),{ExpressionValue::StringValue(s)});
   if(handle<0||bDeleteMe())return;
  }
 }
 if(ended){if(!rx61.empty()&&ReceiveMode()==RMODE_Manual)return;Close();CallEvent(this,NameString("Closed"));}
}
int UTcpLink::ReadText(std::string& s){s.clear();if(LinkMode()==MODE_Line){if(!takeLine(rx61,s))return 0;}else s=takeText(rx61,4096);DataPending()=int(rx61.size());return int(s.size());}
int UTcpLink::SendText(const std::string& s){if(phase61!=2||s.size()>maxQueue-2)return 0;std::string msg=s;if(LinkMode()==MODE_Line)msg+="\r\n";return append(tx61,msg.data(),msg.size())?int(s.size()):0;}
int UTcpLink::ReadBinary(int Count,uint8_t& B){if(Count!=1||rx61.empty())return 0;B=uint8_t(rx61[0]);rx61.erase(0,1);DataPending()=int(rx61.size());return 1;}
int UTcpLink::SendBinary(int Count,uint8_t B){if(Count!=1||phase61!=2)return 0;char c=char(B);return append(tx61,&c,1)?1:0;}
