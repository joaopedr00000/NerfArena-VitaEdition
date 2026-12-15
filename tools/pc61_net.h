#pragma once
#include <psp2/net/net.h>
#include <psp2/sysmodule.h>
#include <psp2/kernel/threadmgr.h>
#include <array>
#include <mutex>
#include <string>
#include <algorithm>
#include "NerfSessionLog.h"
namespace NerfPC61 {
inline std::mutex initLock;
alignas(4096) inline std::array<unsigned char,256*1024> memory{};
inline bool ready=false;
inline bool init(){
 std::lock_guard<std::mutex> lock(initLock);if(ready)return true;
 sceSysmoduleLoadModule(SCE_SYSMODULE_NET);
 int test=sceNetSocket("nerf-probe",SCE_NET_AF_INET,SCE_NET_SOCK_DGRAM,0);
 if(test<0){SceNetInitParam p{memory.data(),int(memory.size()),0};sceNetInit(&p);test=sceNetSocket("nerf-probe",SCE_NET_AF_INET,SCE_NET_SOCK_DGRAM,0);}
 if(test<0){NerfSessionLog::Write("PC61","network init failed="+std::to_string(test),true);return false;}
 sceNetSocketClose(test);ready=true;return true;
}
inline bool pending(int r){return uint32_t(r)==uint32_t(SCE_NET_ERROR_EAGAIN)||uint32_t(r)==uint32_t(SCE_NET_ERROR_EINPROGRESS)||uint32_t(r)==uint32_t(SCE_NET_ERROR_EALREADY);}
inline int open(int type){if(!init())return -1;int s=sceNetSocket("nerf-browser",SCE_NET_AF_INET,type,0);if(s>=0){int one=1;if(sceNetSetsockopt(s,SCE_NET_SOL_SOCKET,SCE_NET_SO_NBIO,&one,sizeof(one))<0){sceNetSocketClose(s);return -1;}}return s;}
inline SceNetSockaddrIn address(uint32_t addr,uint16_t port){SceNetSockaddrIn a{};a.sin_len=sizeof(a);a.sin_family=SCE_NET_AF_INET;a.sin_addr.s_addr=addr;a.sin_port=port;return a;}
inline const SceNetSockaddr* sa(const SceNetSockaddrIn& a){return reinterpret_cast<const SceNetSockaddr*>(&a);}
inline SceNetSockaddr* sa(SceNetSockaddrIn& a){return reinterpret_cast<SceNetSockaddr*>(&a);}
inline int bind(int s,int port,bool next){if(port<0||port>65535)return -1;for(int i=0;i<(next?16:1)&&port+i<=65535;++i){auto a=address(0,sceNetHtons(uint16_t(port+i)));if(sceNetBind(s,sa(a),sizeof(a))==0){unsigned n=sizeof(a);if(sceNetGetsockname(s,sa(a),&n)==0)return sceNetNtohs(a.sin_port);return -1;}}return -1;}
inline bool resolve(std::string host,uint32_t& ip){
 if(!init()||host.empty()||host.size()>253)return false;
 if(host=="master.gamespy.com"||host=="master0.gamespy.com"||host=="master1.gamespy.com")host="master.333networks.com";
 SceNetInAddr a{};if(sceNetInetPton(SCE_NET_AF_INET,host.c_str(),&a)==1){ip=a.s_addr;return ip!=0;}
 int id=sceNetResolverCreate("nerf-dns",nullptr,0);if(id<0)return false;
 int r=sceNetResolverStartNtoa(id,host.c_str(),&a,3000000,1,0);sceNetResolverDestroy(id);
 if(r<0)return false;ip=a.s_addr;return ip!=0;
}
inline uint64_t now(){return sceKernelGetProcessTimeWide();}
}
