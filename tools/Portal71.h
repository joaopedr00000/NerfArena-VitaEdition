#pragma once
#include "Fx71.h"
#include "VitaConfig.h"
#include "VitaLevelEpoch.h"
#include "Packages/Engine/Actors/NavigationPoint/UTeleporter.h"
#include "Packages/Engine/Resources/Level/ULevel.h"
#include <vector>
#include <cmath>
namespace NerfPortals {
inline void Draw(RenderDevice* device,SceneNode* frame,vec3 eye,const Coords& view){
    static const bool enabled=VitaConfigInt("portal_fx",1)!=0;
    if(!enabled || !engine->Level || !engine->LevelInfo)return;
    static ULevel* last=nullptr;
    static int epoch=-1,version=-1;
    static size_t seen=0;
    static bool close=false;
    static vec3 previous(0.f);
    static float previousTime=-1.f;
    static std::vector<size_t> indices;
    auto& actors=engine->Level->Actors;
    const float now=engine->LevelInfo->TimeSeconds();
    const bool changed=last!=engine->Level || epoch!=vitaLevelEpoch;
    const bool reindex=version!=vitaActorsVersion || actors.size()<seen;
    if(changed || reindex){
        indices.clear();seen=0;
        last=engine->Level;epoch=vitaLevelEpoch;version=vitaActorsVersion;
    }
    auto candidate=[](UActor* a){
        return a && (UObject::TryCast<UTeleporter>(a) || a->Class->Name=="NerfTeleporter" ||
                     a->Class->Name=="TeleportTrigger" || a->Class->Name=="NerfTeleport");
    };
    for(;seen<actors.size();++seen)if(candidate(actors[seen]))indices.push_back(seen);
    if(changed)NerfSessionLog::Write("PORTAL71","actors="+std::to_string(indices.size()));
    if(changed || now<previousTime)Fx71::flashUntil=-1.f;
    else if(close && now-previousTime<.15f && dot(eye-previous,eye-previous)>384.f*384.f)
        Fx71::flashUntil=now+.2f;
    close=false;previous=eye;previousTime=now;
    const float tangent=std::tan(frame->FovAngle*.008726646f);
    for(size_t i:indices){
        if(i>=actors.size())continue;
        auto* gate=actors[i];
        if(!candidate(gate)||gate->bDeleteMe())continue;
        auto* tp=UObject::TryCast<UTeleporter>(gate);
        if(tp && !tp->bEnabled() && !tp->URL().empty())continue;
        const float r=std::clamp(gate->CollisionRadius()*1.45f,48.f,112.f);
        const float h=std::max(r*1.42f,std::min(164.f,gate->CollisionHeight()));
        const vec3 base=gate->Location()-vec3(0,0,gate->CollisionHeight());
        const vec3 center=base+vec3(0,0,h);
        const vec3 d=center-eye;
        if(d.x*d.x+d.y*d.y<r*r*2.25f && std::abs(d.z)<h*1.35f)close=true;
        const float z=dot(d,view.XAxis);
        if(z < -h || dot(d,d)>3600.f*3600.f)continue;
        const float span=std::max(0.f,z)*tangent+2*h;
        if(std::abs(dot(d,view.YAxis))>span || std::abs(dot(d,view.ZAxis))>span)continue;
        // Upright energy column. Both the core and the pad use the same texture.
        const float len=std::sqrt(d.x*d.x+d.y*d.y);
        if(len<1.f)continue;
        const vec3 right=vec3(-d.y,d.x,0)*(r/len),up(0,0,h);
        const vec3 axis=vec3(d.x,d.y,0)*(r/len);
        GouraudVertex verts[12]{};
        int n=0;
        auto quad=[&](vec3 c,vec3 x,vec3 y,vec3 color){
            for(int k:{0,1,2,0,2,3}){
                const bool b=k==1||k==2,t=k>=2;
                auto& v=verts[n++];
                v.Point=c+(b?x:-x)+(t?y:-y);
                v.Light=color;v.Alpha=1.f;
                v.UV=vec2(b?64.f:0.f,t?0.f:128.f);
            }
        };
        quad(center,right,up,vec3(1.f));
        quad(base+vec3(0,0,2),right,axis,vec3(.25f,.85f,.55f));
        auto tex=Fx71::image(9+(int(now*15.f)&7));
        device->DrawGouraudTriangles(frame,tex,verts,4,PF_Translucent|PF_Unlit|PF_TwoSided);
    }
}
}
