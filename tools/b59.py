"""B59: B57 performance baseline, scoped projectile and slide compatibility."""
from pathlib import Path
import sys, shutil
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    actors=e/"Packages/Engine/Actors"
    shutil.copyfile(Path(__file__).with_name("gameplay59.h"),v/"gameplay59.h")
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B57" not in s: raise RuntimeError(name)
        p.write_text(s.replace("B57-HudPacing","B59-Gameplay").replace("B57","B59"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,57)","NerfObsolete(item.d_name,59)")
    edit(v/"CMakeLists.txt",'"00.57"','"00.59"')
    with (v/"render.cfg").open("a") as f:
        f.write("\nsecretshot_center=1\nprojectile_contact=1\nslide_contact=1\n")
    # Keep the original physical muzzle spawn and world obstruction.
    # Only a primary projectile from the local player's Secret Shot is
    # corrected; no target scan, aim magnetism, homing, hitbox or damage boost.
    p=actors/"UActor.cpp"
    s=once(p.read_text(),'#include "UActor.h"','#include "UActor.h"\n#include "Packages/Engine/Actors/Inventory/UWeapon.h"\n#include "gameplay59.h"\n#include "VitaConfig.h"\n#include "NerfSessionLog.h"')
    anchor="actor->Rotation() = rotation;"
    s=once(s,anchor,"""// Rotation must be set before the projectile's Spawned/BeginPlay
    // script initializes its velocity from it.
    static const bool center59=VitaConfigInt("secretshot_center",1)!=0;
    if(center59 && engine->LaunchInfo.IsNerfArenaBlast()) {
        auto* player=UObject::TryCast<UPlayerPawn>(engine->viewport->Actor());
        auto* weapon=UObject::TryCast<UWeapon>(this);
        if(!weapon && player==this)weapon=player->Weapon();
        if(player && weapon && player->Weapon()==weapon && weapon->Owner()==player &&
           SpawnClass==weapon->ProjectileClass() && SpawnRotation) {
            static unsigned shotLogs59=0;
            const bool secret=NerfGameplay59::SecretShot(weapon->Class->Name.ToString()) ||
                NerfGameplay59::SecretShot(weapon->ItemName());
            if(secret){
                const auto view=player->ViewRotation();
                const vec3 forward=Coords::Rotation(view).XAxis;
                const vec3 eye=player->Location()+vec3(0.f,0.f,player->EyeHeight());
                vec3 target=eye+forward*4096.f,normal{};
                player->Trace(target,normal,target,eye,true,vec3(0.f));
                vec3 corrected{};
                if(NerfGameplay59::ForwardConvergence(location,target,forward,corrected))
                    rotation=Rotator::FromVector(corrected);
            }
            if(shotLogs59++<32)NerfSessionLog::Write("SHOT59","weapon="+weapon->Class->Name.ToString()+
                " projectile="+SpawnClass->Name.ToString()+" center="+std::to_string(secret)+
                " pitch="+std::to_string(rotation.Pitch)+" yaw="+std::to_string(rotation.Yaw));
        }
    }
    actor->Rotation() = rotation;""")
    # Do not modify any other weapon's aim. Prevent aliasing between the
    # trace's out hitLocation and its in traceEnd.
    s=once(s,"player->Trace(target,normal,target,eye,true,vec3(0.f));","const vec3 traceEnd=target;\n                player->Trace(target,normal,traceEnd,eye,true,vec3(0.f));")
    p.write_text(s)
    p=actors/"UActor_PhysProjectile.cpp"
    s=once(p.read_text(),'#include "UActor.h"','#include "UActor.h"\n#include "Packages/Core/UClass.h"\n#include "VitaConfig.h"\n#include "NerfSessionLog.h"')
    s=once(s,"if (dot(Velocity(), Velocity()) > maxSpeed * maxSpeed)","if ((!engine->LaunchInfo.IsNerfArenaBlast() || maxSpeed>0.f) && dot(Velocity(), Velocity()) > maxSpeed * maxSpeed)")
    s=once(s,"CollisionHit hit = TryMove(Velocity() * elapsed);","""CollisionHit hit = TryMove(Velocity() * elapsed);
    if (bDeleteMe() || bJustTeleported())return;
    static const bool contact59=VitaConfigInt("projectile_contact",1)!=0;
    if(contact59 && engine->LaunchInfo.IsNerfArenaBlast() && projectile &&
       hit.Fraction<1.f && hit.Actor && hit.Actor!=Instigator() &&
       UObject::TryCast<UPawn>(hit.Actor) && !hit.Actor->bDeleteMe() &&
       bCollideActors() && hit.Actor->bCollideActors()) {
        static unsigned contactLogs59=0;
        if(contactLogs59++<32)NerfSessionLog::Write("SHOT_CONTACT59","projectile="+Class->Name.ToString()+
            " pawn="+hit.Actor->Class->Name.ToString());
        Touch(hit.Actor);
        if(bDeleteMe() || bJustTeleported())return;
    }""")
    p.write_text(s)

    # Store only short-lived contact state on each actor; never disable
    # fall damage globally or write Health. The original Landed event
    # remains the authority for damage.
    p=actors/"UActor.h"
    s=once(p.read_text(),'#include "Math/bbox.h"','#include "Math/bbox.h"\n#include "gameplay59.h"')
    s=once(s,"void PhysLanded(UActor* hitActor, const vec3& hitNormal);","void PhysLanded(UActor* hitActor, const vec3& hitNormal);\n    NerfGameplay59::Slide slide59;")
    p.write_text(s)
    p=actors/"UActor_PhysFalling.cpp"
    s=once(p.read_text(),'#include "UActor.h"','#include "UActor.h"\n#include "VitaConfig.h"\n#include "NerfSessionLog.h"')
    s=once(s,"UPawn* pawn = UObject::TryCast<UPawn>(this);","""UPawn* pawn = UObject::TryCast<UPawn>(this);
    static const bool slideOn59=VitaConfigInt("slide_contact",1)!=0;
    const bool slidePawn59=slideOn59 && pawn && !bBounce() && engine->LaunchInfo.IsNerfArenaBlast();
    if(slidePawn59)slide59.tick(elapsed);
    else slide59.clear();""")
    # The normal speed, not total downhill velocity, measures an impact.
    s=once(s,"// We hit a slope. Try to follow it.","""// We hit a slope. Try to follow it.
                    if(slidePawn59 && hit.Actor==Level())
                        slide59.contact(hit.Normal.z,std::max(0.f,-dot(velocity,hit.Normal)),velocity.z);
                    else slide59.clear();""")
    # Account for original landing callbacks in both branches. Only after
    # recent gentle contact, and never on a moving object or upward jump.
    old="PhysLanded(hit.Actor, hit.Normal);"
    if s.count(old)!=2:raise RuntimeError("expected two falling landing sites")
    s=s.replace(old,"""if(slidePawn59 && hit.Actor==Level() && slide59.recent()){
                                const float before=velocity.z;
                                velocity.z=slide59.landingZ(before);
                                if(velocity.z!=before)NerfSessionLog::Write("SLIDE59","before_z="+
                                    std::to_string(before)+" landing_z="+std::to_string(velocity.z));
                            }
                            slide59.clear();
                            PhysLanded(hit.Actor, hit.Normal);""")
    p.write_text(s)
    edit(actors/"UActor_PhysWalking.cpp","void UActor::TickWalking(float elapsed)\n{","void UActor::TickWalking(float elapsed)\n{\n    slide59.clear();")
    print("B59: centered Secret Shot primary projectile, blocked pawn touch, recent gentle slope landing, B57 performance baseline.")
if __name__=="__main__":main(Path(sys.argv[1]))
