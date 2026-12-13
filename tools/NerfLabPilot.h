#pragma once
#include "NerfLabRunner.h"
#include "Packages/Engine/Actors/Pawn/UPlayerPawn.h"
#include "Packages/Engine/Actors/NavigationPoint/UNavigationPoint.h"
#include "Packages/Engine/Actors/Info/ULevelInfo.h"
#include <cmath>
#include <algorithm>
#include <array>
namespace NerfLabPilot {
struct Pilot {
    int phase=-1;
    bool valid=false,goalValid=false;
    vec3 last{},goal{},previousGoal{};
    uint64_t lastPlan=0,lastSample=0,lastFire=0,lastJump=0,lastLog=0;
    uint64_t recoveryUntil=0,lastRespawn=0,stuckSince=0,lastGoalPlan=0,lastRay=0;
    unsigned recovery=0,plans=0,fire=0,jumps=0,respawns=0,checks=0;
    double moved=0,measureMoved=0,lastDistance=0;
    unsigned measureFrames=0,measureMoving=0;
    uint64_t pilotUs=0;
    uint32_t rng=12345;
    float turnSign=1.f;
    float lastYaw=0,freeHeading=0;
    bool freeAhead=true;
    unsigned yawStill=0;
    void Reset(int n){
        *this=Pilot{};
        phase=n;rng=12345u;
    }
    uint32_t Random(){rng=rng*1664525u+1013904223u;return rng;}
};
inline Pilot pilot;
inline float Wrap(float a){return std::remainder(a,6.28318530718f);}
inline float XY2(vec3 a){return a.x*a.x+a.y*a.y;}
inline bool Active(){
    static const bool enabled=VitaConfigInt("lab_pilot",1)!=0;
    return enabled && NerfLab::started && !NerfLab::done;
}
inline NerfLab::Motion Snapshot(){
    const auto& p=pilot;
    return {p.measureMoved,p.measureFrames?100.0*p.measureMoving/p.measureFrames:0.0,p.measureFrames,p.pilotUs,p.fire,p.recovery};
}
inline void Report(bool final){
    if(!Active())return;
    const auto& p=pilot;
    const double moving=p.measureFrames?100.0*p.measureMoving/p.measureFrames:0;
    NerfSessionLog::Write("LAB_MOTION","phase="+std::to_string(NerfLab::phase+1)+
        " profile="+NerfLab08::Names[NerfLab::phase]+" final="+std::to_string(final)+
        " distance="+std::to_string(p.measureMoved)+" moving_pct="+std::to_string(moving)+
        " frames="+std::to_string(p.measureFrames)+" plans="+std::to_string(p.plans)+
        " reach_checks="+std::to_string(p.checks)+" recoveries="+std::to_string(p.recovery)+
        " fire_commands="+std::to_string(p.fire)+" jumps="+std::to_string(p.jumps)+
        " respawns="+std::to_string(p.respawns)+" pilot_us="+std::to_string(p.pilotUs),true);
}
inline bool PickGoal(UPlayerPawn* player,ULevelInfo* info){
    auto& p=pilot;
    struct Candidate{UNavigationPoint* node=nullptr;float score=-1e30f;};
    std::array<Candidate,6> best{};
    const vec3 pos=player->Location();
    const float yaw=player->ViewRotation().YawRadians();
    const vec3 fwd(std::cos(yaw),std::sin(yaw),0.f);
    unsigned count=0;
    for(auto* n=info->NavigationPointList();n && count<8192;n=n->nextNavigationPoint(),++count){
        if(n->bDeleteMe())continue;
        const vec3 d=n->Location()-pos;
        const float ds=XY2(d);
        if(ds<90.f*90.f || ds>850.f*850.f || std::abs(d.z)>96.f)continue;
        const float dist=std::sqrt(ds);
        const float align=(d.x*fwd.x+d.y*fwd.y)/dist;
        const float repeat=XY2(n->Location()-p.previousGoal)<120.f*120.f?400.f:0.f;
        const float score=220.f*align-std::abs(dist-360.f)*0.35f-repeat+
            float(p.Random()&63u);
        for(size_t i=0;i<best.size();++i)if(score>best[i].score){
            for(size_t j=best.size()-1;j>i;--j)best[j]=best[j-1];
            best[i]={n,score};break;
        }
    }
    ++p.plans;
    for(const auto& c:best){
        if(!c.node)break;
        ++p.checks;
        if(player->ActorReachable(c.node,false)){
            p.previousGoal=p.goal;p.goal=c.node->Location();p.goalValid=true;return true;
        }
    }
    p.goalValid=false;return false;
}
struct Output {float forward=0,strafe=0,mouseX=0,mouseY=0;bool fire=false,jump=false,respawn=false;};
inline Output Step(UPlayerPawn* player,ULevelInfo* info,float dt){
    Output o{};
    if(!Active() || !player || !info)return o;
    auto& p=pilot;
    if(p.phase!=NerfLab::phase)p.Reset(NerfLab::phase);
    const auto begin=NerfFrameMetrics::Now();
    struct Timer{uint64_t begin;~Timer(){if(NerfLab::measuring)pilot.pilotUs+=NerfFrameMetrics::Now()-begin;}}timer{begin};
    const auto now=begin;
    if(NerfLab::measuring)++p.measureFrames;
    if(player->Health()<=0){
        p.valid=false;p.goalValid=false;
        if(now-p.lastRespawn>=1500000){o.respawn=true;p.lastRespawn=now;++p.respawns;}
        return o;
    }
    static const int routeMs=std::clamp(VitaConfigInt("lab_pilot_route_ms",900),400,3000);
    static const float speed=float(std::clamp(VitaConfigInt("lab_pilot_speed",6000),1000,9000));
    static const bool shoot=VitaConfigInt("lab_pilot_fire",1)!=0;
    const vec3 pos=player->Location();
    const float yaw=player->ViewRotation().YawRadians();
    if(p.valid){
        const float d=std::sqrt(XY2(pos-p.last));
        // Exclude spawn/teleport jumps from distance statistics.
        if(d<220.f){
            p.moved+=d;
            if(NerfLab::measuring){
                p.measureMoved+=d;
                if(d>0.30f)++p.measureMoving;
            }
        }
    }else{
        p.stuckSince=now;p.lastSample=now;p.valid=true;p.lastYaw=yaw;p.lastDistance=p.moved;
    }
    p.last=pos;
    if(now-p.lastSample>=1000000){
        if(p.moved<p.lastDistance+24.0 && now-p.stuckSince>=900000){
            ++p.recovery;p.recoveryUntil=now+1100000;
            p.turnSign=(p.Random()&0x80000000u)?1.f:-1.f;p.goalValid=false;p.lastPlan=0;
            p.stuckSince=now;
        }else if(p.moved>=p.lastDistance+24.0)p.stuckSince=now;
        p.lastDistance=p.moved;
        p.lastSample=now;
    }
    if(p.goalValid && XY2(p.goal-pos)<70.f*70.f)p.goalValid=false;
    if(now>=p.recoveryUntil && (!p.lastPlan || now-p.lastPlan>=uint64_t(routeMs)*1000)){
        if(!p.goalValid || now-p.lastGoalPlan>=uint64_t(routeMs)*3000){PickGoal(player,info);p.lastGoalPlan=now;}
        p.lastPlan=now;
    }
    float desired=yaw;
    if(now<p.recoveryUntil){
        desired=yaw+p.turnSign*1.15f;
        o.forward=-speed*.45f;o.strafe=p.turnSign*speed*.65f;
    }else if(p.goalValid){
        const vec3 delta=p.goal-pos;
        desired=std::atan2(delta.y,delta.x);
        const float err=Wrap(desired-yaw);
        o.forward=speed*(std::abs(err)<1.1f?1.f:.32f);
        o.strafe=std::clamp(err*speed*.35f,-speed*.55f,speed*.55f);
    }else{
        // Follow free space with three local rays if no waypoint is
        // reachable. Steering remains subject to collision and physics.
        const vec3 eye=pos+vec3(0.f,0.f,16.f);
        auto clear=[&](float a){return player->FastTrace(eye+vec3(std::cos(a)*170.f,std::sin(a)*170.f,0.f),eye);};
        if(!p.lastRay || now-p.lastRay>=150000){
            p.freeAhead=clear(yaw);
            if(!p.freeAhead){
                const bool l=clear(yaw+.85f),r=clear(yaw-.85f);
                p.freeHeading=yaw+(l&&!r?.85f:r&&!l?-.85f:p.turnSign*1.2f);
            }else p.freeHeading=yaw+p.turnSign*.18f;
            p.lastRay=now;
        }
        desired=p.freeHeading;o.forward=speed*(p.freeAhead?1.f:.35f);
    }
    // Use the original aMouseX path rather than writing camera coordinates.
    // Feedback on heading naturally adapts to actual script sensitivity.
    const float err=Wrap(desired-yaw);
    o.mouseX=std::clamp(err*1000.f,-1100.f,1100.f);
    o.mouseY=std::clamp(std::sin(float(now-NerfLab::phaseBegin)*.000001f*.8f)*55.f,-60.f,60.f);
    if(std::abs(Wrap(yaw-p.lastYaw))<.001f && std::abs(err)>.35f)++p.yawStill;
    else p.yawStill=0;
    p.lastYaw=yaw;
    // If a game script ignores aMouseX, feed the other native turn axis.
    // Caller applies it only after repeated no-turn observations.
    if(p.yawStill>90)o.mouseX=std::clamp(err*1600.f,-1800.f,1800.f);
    if(shoot && now-p.lastFire>=700000){o.fire=true;p.lastFire=now;++p.fire;}
    if(now-p.lastJump>=4500000 && (now<p.recoveryUntil || (p.Random()&3u)==0)){
        o.jump=true;p.lastJump=now;++p.jumps;
    }
    (void)dt;
    return o;
}
}
