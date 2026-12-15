#pragma once
#include "peer60_wire.h"
#include "peer60_actor.h"
#include "Engine.h"
#include "Package/PackageManager.h"
#include "Package/Package.h"
#include "Packages/Core/UClass.h"
#include "Packages/Engine/UViewport.h"
#include "Packages/Engine/Actors/Pawn/UPlayerPawn.h"
#include "Packages/Engine/Actors/Info/ULevelInfo.h"
#include "Packages/Engine/Resources/Level/ULevel.h"
#include "Packages/Engine/Resources/Mesh/UMesh.h"
#include "NerfSessionLog.h"
#include <psp2/net/net.h>
#include <psp2/sysmodule.h>
#include <psp2/kernel/rng.h>
#include <psp2/kernel/threadmgr.h>
#include <fstream>
#include <algorithm>
namespace NerfPeer60 {
inline ULevel* ghostLevel=nullptr;
inline void hide(){if(ghost){ghost->bHidden()=true;ghost->RemoveFromBspNode();}}
inline void forget(){hide();ghost=nullptr;ghostLevel=nullptr;}
inline bool endpointEqual(const SceNetSockaddrIn& a,const SceNetSockaddrIn& b){return a.sin_addr.s_addr==b.sin_addr.s_addr&&a.sin_port==b.sin_port;}
struct Runtime{
    bool attempted=false,host=false,hasPeer=false,ownNet=false;
    int fd=-1;Key key{};Gate gate{};State incoming{};
    uint32_t seq=0;uint64_t lastSend=0,lastSeen=0,lastState=0,lastReport=0;
    unsigned sent=0,received=0,rejected=0,sendErrors=0;
    SceNetSockaddrIn peer{};
    alignas(4096) std::array<uint8_t,256*1024> memory{};
    void log(const std::string& s){NerfSessionLog::Write("PEER60",s,true);}
    bool newNonce(){uint64_t nonce=0;if(sceKernelGetRandomNumber(&nonce,sizeof(nonce))<0||!nonce)return false;gate.reset(nonce);seq=0;lastState=0;return true;}
    void close(){if(fd>=0){sceNetSocketClose(fd);fd=-1;}if(ownNet){sceNetTerm();ownNet=false;}}
    void init(){
        attempted=true;
        std::ifstream f("ux0:data/nerfvita/peer.cfg");
        if(!f)return;
        std::string role,ip,secret;unsigned port=27777;
        std::string line;
        while(std::getline(f,line)){
            if(line.size()>256)continue;
            if(!line.empty()&&line.back()=='\r')line.pop_back();
            auto pos=line.find('=');if(pos==std::string::npos)continue;
            auto k=line.substr(0,pos),v=line.substr(pos+1);
            if(k=="mode")role=v;else if(k=="peer")ip=v;else if(k=="key")secret=v;
            else if(k=="port"){try{size_t n=0;unsigned long p=std::stoul(v,&n);if(n!=v.size()||p<1024||p>65535){log("invalid port");return;}port=unsigned(p);}catch(...){log("invalid port");return;}}
        }
        if(role=="off"||role.empty())return;
        if((role!="host"&&role!="join")||!parseKey(secret,key)){log("invalid config: mode or 32-hex key");return;}
        host=role=="host";
        sceSysmoduleLoadModule(SCE_SYSMODULE_NET);
        peer.sin_len=sizeof(peer);peer.sin_family=SCE_NET_AF_INET;peer.sin_port=sceNetHtons(uint16_t(port));
        if(!host){if(sceNetInetPton(SCE_NET_AF_INET,ip.c_str(),&peer.sin_addr)!=1){log("invalid peer IPv4");return;}hasPeer=true;}
        fd=sceNetSocket("nerfpeer60",SCE_NET_AF_INET,SCE_NET_SOCK_DGRAM,0);
        if(fd<0){
            SceNetInitParam param{memory.data(),int(memory.size()),0};
            int n=sceNetInit(&param);ownNet=n==0;
            fd=sceNetSocket("nerfpeer60",SCE_NET_AF_INET,SCE_NET_SOCK_DGRAM,0);
            if(fd<0){log("socket failed="+std::to_string(fd));close();return;}
        }
        int one=1;
        if(sceNetSetsockopt(fd,SCE_NET_SOL_SOCKET,SCE_NET_SO_NBIO,&one,sizeof(one))<0){log("nonblocking failed");close();return;}
        SceNetSockaddrIn local{};local.sin_len=sizeof(local);local.sin_family=SCE_NET_AF_INET;
        local.sin_port=sceNetHtons(host?uint16_t(port):0);
        int bound=sceNetBind(fd,reinterpret_cast<SceNetSockaddr*>(&local),sizeof(local));
        if(bound<0||!newNonce()){log("bind or RNG failed="+std::to_string(bound));close();return;}
        log(std::string("ready mode=")+role+" port="+std::to_string(port)+" snapshot_hz=20");
    }
    void poll(uint64_t now){
        for(unsigned i=0;i<8;++i){
            uint8_t buf[128];SceNetSockaddrIn from{};unsigned len=sizeof(from);
            int n=sceNetRecvfrom(fd,buf,sizeof(buf),0,reinterpret_cast<SceNetSockaddr*>(&from),&len);
            if(n<0)break;
            State s;
            if(len!=sizeof(from)||from.sin_family!=SCE_NET_AF_INET||!decode(key,buf,size_t(n),s)||s.nonce==gate.local){++rejected;continue;}
            if(hasPeer&&!endpointEqual(peer,from)){++rejected;continue;}
            if(gate.remote&&gate.remote!=s.nonce){++rejected;continue;}
            if(!hasPeer){peer=from;hasPeer=true;}
            if(!gate.remote)lastSeen=now;
            bool was=gate.connected;
            if(gate.observe(s)){incoming=s;lastSeen=lastState=now;++received;if(!was)log("connected authenticated");}
        }
        if(hasPeer&&gate.remote&&now-lastSeen>5000000ULL){
            log("timeout; session reset");if(!newNonce()){close();return;}
            if(host)hasPeer=false;
        }
    }
    void send(uint64_t now,State s){
        if(!hasPeer||now-lastSend<50000)return;
        lastSend=now;s.nonce=gate.local;s.echo=gate.remote;s.seq=++seq;
        auto b=encode(key,s);
        int n=sceNetSendto(fd,b.data(),b.size(),0,reinterpret_cast<SceNetSockaddr*>(&peer),sizeof(peer));
        if(n==int(b.size()))++sent;else ++sendErrors;
    }
};
inline Runtime runtime;
inline void tick(Engine* e){
    if(!e->LaunchInfo.IsNerfArenaBlast())return;
    auto& n=runtime;
    if(!n.attempted)n.init();
    if(n.fd<0)return;
    const uint64_t now=sceKernelGetProcessTimeWide();
    if(ghostLevel!=e->Level){ghost=nullptr;ghostLevel=e->Level;}
    n.poll(now);if(n.fd<0){hide();return;}
    auto* p=e->viewport?e->viewport->Actor():nullptr;
    State local;
    if(p&&e->Level&&e->LevelInfo&&p->Mesh()){
        const auto& map=e->LevelInfo->URL.Map;
        if(map.find("PM-")==0||map.find("pm-")==0){
            local.map=hash(map);local.visible=p->Health()>0;
            const auto pos=p->Location();local.x=pos.x;local.y=pos.y;local.z=pos.z;
            local.yaw=unsigned(p->Rotation().Yaw)&65535;
            local.anim=hash(p->AnimSequence().ToString());local.frame=std::clamp(p->AnimFrame(),-1.f,2.f);
        }
    }
    n.send(now,local);
    const auto& s=n.incoming;
    if(!n.gate.connected||!n.lastState||now-n.lastState>1000000ULL||!local.map||s.map!=local.map||!s.visible||!p||!p->Mesh()){
        hide();
    }else{
        if(!ghost){
            try{
                // Native visual proxy, never invokes Spawned/BeginPlay and never
                // enters the pawn list, collision hash or script tick.
                auto* cls=e->packages->FindClass("Engine.Actor");
                if(!cls){n.log("visual proxy class unavailable");return;}
                auto* a=UObject::Cast<UActor>(e->LevelPackage->NewObject("NerfPeerVisual60",cls,ObjectFlags::Transient,true));
                a->Outer()=e->Level->Outer();a->XLevel()=e->Level;a->Level()=e->LevelInfo;
                a->bCollideActors()=false;a->bBlockActors()=false;a->bBlockPlayers()=false;a->bCollideWorld()=false;
                a->bCollideWhenPlacing()=false;a->bNoDelete()=true;a->bStatic()=false;a->bMovable()=true;
                a->bHidden()=true;a->Role()=ROLE_SimulatedProxy;a->Physics()=PHYS_None;
                a->Index=int(e->Level->Actors.size());e->Level->Actors.push_back(a);ghost=a;
                n.log("visual proxy created");
            }catch(...){n.log("visual proxy create failed");n.close();return;}
        }
        auto* a=ghost;
        a->Mesh()=p->Mesh();a->Skin()=p->Skin();a->DrawScale()=p->DrawScale();a->DrawType()=DT_Mesh;
        for(unsigned i=0;i<8;++i)a->MultiSkins()[i]=p->MultiSkins()[i];
        a->bOwnerNoSee()=false;a->bOnlyOwnerSee()=false;
        const vec3 target(s.x,s.y,s.z);
        if(a->bHidden()||dot(target-a->Location(),target-a->Location())>256.f*256.f)a->Location()=target;
        else a->Location()=a->Location()+(target-a->Location())*.35f;
        a->OldLocation()=a->Location();a->Rotation()=Rotator(0,int(s.yaw),0);
        a->Region()=a->FindRegion();
        a->bHidden()=a->Region().ZoneNumber==0;
        for(const auto& anim:a->Mesh()->AnimSeqs){
            if(hash(anim.Name.ToString())==s.anim){a->AnimSequence()=anim.Name;a->AnimFrame()=s.frame;break;}
        }
    }
    if(now-n.lastReport>=5000000ULL){n.lastReport=now;
        n.log("state="+std::to_string(n.gate.connected)+" tx="+std::to_string(n.sent)+" rx="+std::to_string(n.received)+
              " reject="+std::to_string(n.rejected)+" send_errors="+std::to_string(n.sendErrors)+" visible="+std::to_string(ghost&&!ghost->bHidden()));
    }
}
}
