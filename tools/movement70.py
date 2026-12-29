"""Apply after B62's swept slide exit and native WarBot navigation."""
from cortex_a9 import once

def apply(actors):
    for mode in ("Walking","Falling","Flying"):
        p=actors/f"UActor_Phys{mode}.cpp"
        s=once(p.read_text(),'#include "Engine.h"','''#include "Engine.h"
#include "Package/Package.h"
#include "NerfGameplay.h"
#include "VitaConfig.h"
#include "NerfSessionLog.h"''')
        start=s.index(f"void UActor::Tick{mode}(")
        head,s=s[:start],s[start:]
        if mode=="Walking":
            head=once(head,"if (engine->LaunchInfo.IsKnowWonder() && Physics() != PHYS_Walking)",
                      "if (ShouldAbortMovementTick(PHYS_Walking) || bJustTeleported())")
            head=once(head,"if (TryStepToGround(stepDownDelta))","""const bool grounded70=TryStepToGround(stepDownDelta);
    if(ShouldAbortMovementTick(PHYS_Walking) || bJustTeleported()) return true;
    if (grounded70)""")
        anchor="UZoneInfo* zone = Region().Zone;"
        s=once(s,anchor,anchor+'''
    static const bool assist70=VitaConfigInt("slide_assist",1)!=0;
    static const float cap70=float(std::clamp(VitaConfigInt("slide_speed",1200),500,2000));
    const auto pos70=Location();
    const bool chute70=assist70 && pos70.z < -850 && pos70.z > -3400 &&
        pos70.x > -1150 && pos70.x < 32 && pos70.y > -350 && pos70.y < 6100 &&
        engine->LevelPackage && engine->LevelPackage->GetPackageName()=="PM-Amateur" &&
        UObject::TryCast<UPlayerPawn>(this);
''')
        if mode=="Walking":
            s=once(s,"ApplyMovementAcceleration(elapsed, accelRate, zone->ZoneGroundFriction(), maxSpeed);",'''
    static const float scale70=std::clamp(VitaConfigInt("bot_speed_pct",110),90,125)*.01f;
    if(!player && pawn->NerfBot62() && maxSpeed>0.f){
        maxSpeed*=scale70;
        accelRate*=scale70;
    }
    if(chute70 && (NerfGameplay::approach(pos70.x,pos70.y,pos70.z,Region().ZoneNumber) ||
          NerfGameplay::downhill(pos70.y,zone->ZoneGravity().y,Velocity().y) ||
          (zone->ZoneGroundFriction()==0.f && zone->ZoneGravity().y>0.f))){
        Velocity().x=NerfGameplay::steer(pos70.x,Velocity().x,elapsed);
        Velocity().y=NerfGameplay::glide(Velocity().y,elapsed,cap70);
    }else if(chute70 && pos70.y>900.f && Velocity().y>maxSpeed && Acceleration().y>=0.f){
        // Coast across the gravity boundary instead of snapping to walking speed.
        Velocity().y=std::max(maxSpeed,Velocity().y-650.f*elapsed);
    }else ApplyMovementAcceleration(elapsed, accelRate, zone->ZoneGroundFriction(), maxSpeed);''')
            s=once(s,"RecomputeVelocityFromDisplacement(elapsed);",'''if (ShouldAbortMovementTick(PHYS_Walking) || bJustTeleported()) return;
    RecomputeVelocityFromDisplacement(elapsed);''')
        elif mode=="Flying":
            s=once(s,"ApplyMovementAcceleration(elapsed, pawn->AccelRate(), zone->ZoneFluidFriction(), maxSpeed);",'''
    const bool launch70=chute70 && pos70.y>900 && Velocity().y>0.f;
    if(launch70) Velocity()=normalize(Velocity())*cap70;
    else ApplyMovementAcceleration(elapsed, pawn->AccelRate(), zone->ZoneFluidFriction(), maxSpeed);''')
            s=once(s,"if (!engine->LaunchInfo.IsKnowWonder())","if (!launch70 && !engine->LaunchInfo.IsKnowWonder())")
            s=once(s," * (1.0f - hit.Fraction);",";") # moveDelta already uses timeLeft
        else:
            s=once(s,"if (pawn && curSpeedSquared >=",'''const bool ramp70=chute70 && velocity.z<=0.f &&
        NerfGameplay::approach(pos70.x,pos70.y,pos70.z,Region().ZoneNumber);
    if(ramp70){
        newVelocity.x=NerfGameplay::steer(pos70.x,velocity.x,elapsed);
        newVelocity.y=NerfGameplay::glide(velocity.y,elapsed,cap70);
    }else if(chute70 && velocity.z<=0.f && NerfGameplay::downhill(pos70.y,gravityVector.y,velocity.y)){
        newVelocity.y=std::min(cap70,std::max(newVelocity.y,NerfGameplay::glide(velocity.y,elapsed,cap70)));
    }else if(chute70 && zone->ZoneGroundFriction()==0.f && gravityVector.y>0.f){
        newVelocity.y=std::min(newVelocity.y,cap70);
    }else if (pawn && curSpeedSquared >=''')
            s=once(s,"slide59.clear();\n        PhysLanded(floor,normal);",'''// Keep Landed and the game's damage rules for every ordinary fall.
        if(ramp70 && floor==Level() && normal.z>.7f && velocity.z<0.f){
            static const bool trace=VitaConfigInt("slide_trace",0)!=0;
            static unsigned logged=0;
            if(trace && logged++<12) NerfSessionLog::Write("RAMP70","landing vz="+std::to_string(velocity.z));
            velocity.z=0.f;
        }
        slide59.clear();
        PhysLanded(floor,normal);''')
            s=once(s,"if (hit.Fraction < 1.0f && hit.Normal.z > 0.7071f)",'''
                        if(ShouldAbortMovementTick(PHYS_Falling) || bJustTeleported()) return;
                        // At the side seam the original slope projection may be zero.
                        // Sweep towards the centre before trying downhill again.
                        if(ramp70 && hit.Actor==Level() && hit.Fraction<.01f &&
                           dot(Location()-start62,Location()-start62)<.01f && timeLeft>0.f){
                            const float dx=std::clamp(-560.f-pos70.x,-360.f*timeLeft,360.f*timeLeft);
                            const vec3 recovery(dx,180.f*timeLeft,0.f);
                            hit=TryMove(recovery+slope62*.35f);
                            ++NerfAI62::slideRetry;
                            if(ShouldAbortMovementTick(PHYS_Falling) || bJustTeleported()) return;
                            static const bool trace=VitaConfigInt("slide_trace",0)!=0;
                            static unsigned logged=0;
                            if(trace && logged++<12) NerfSessionLog::Write("RAMP70","seam x="+
                                std::to_string(pos70.x)+" y="+std::to_string(pos70.y)+" fraction="+std::to_string(hit.Fraction));
                        }
                        if (hit.Fraction < 1.0f && hit.Normal.z > 0.7071f)''')
            s=once(s,"if (dot(moveDelta, alignedDelta) >= 0.0f)","if (ramp70 || dot(moveDelta, alignedDelta) >= 0.0f)")
        if mode!="Walking":
            guard=f"\n            if(ShouldAbortMovementTick(PHYS_{mode}) || bJustTeleported()) return;"
            for call in ("CollisionHit hit = TryMove(moveDelta);","hit = TryMove(alignedDelta);"):
                s=once(s,call,call+guard)
            s=s.replace("FireHitWall(hit);","FireHitWall(hit);"+guard)
        p.write_text(head+s)
    p=actors/"Pawn/UPawn_Tick.cpp"
    s=once(p.read_text(),'#include "UPawn.h"','#include "UPawn.h"\n#include "NerfGameplay.h"')
    anchor="if (distSqr < 1.0f || distSqr < velocitySqr * 0.05f)"
    if s.count(anchor)!=2: raise RuntimeError("unexpected movement tests")
    s=s.replace(anchor,'''static const bool steer=VitaConfigInt("bot_steering",1)!=0;
        if (steer && NerfBot62() ? distSqr < NerfGameplay::arrivalSquared(velocitySqr,CollisionRadius())
                               : (distSqr < 1.f || distSqr < velocitySqr*.05f))''')
    s=once(s,"Destination() = newDestination;\n\tif (engine->LaunchInfo.ue1Version > 219)",'''static const bool steer70=VitaConfigInt("bot_steering",1)!=0;
    if(steer70 && NerfBot62()){
        MoveTarget()=nullptr;
        bReducedSpeed()=false;
        DesiredSpeed()=MaxDesiredSpeed();
        Focus()=newTarget->Location();
    }
    Destination() = newDestination;
    if (engine->LaunchInfo.ue1Version > 219)''')
    p.write_text(s)
