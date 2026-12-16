"""B63: original scripts plus native nearest-seed AI, 16-bot offline test and slide exit."""
from pathlib import Path
import sys,shutil
from cortex_a9 import once,edit

def main(root):
    v=root/"vita";e=root/"src/engine/SurrealEngine";actors=e/"Packages/Engine/Actors";pawn=actors/"Pawn"
    shutil.copyfile(Path(__file__).with_name("ai62.h"),v/"ai62.h")
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name;s=p.read_text()
        if "B61" not in s:raise RuntimeError(name)
        p.write_text(s.replace("B61-PCBrowser","B63-CPU").replace("B61","B63"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,61)","NerfObsolete(item.d_name,63)")
    edit(v/"CMakeLists.txt",'"00.61"','"00.63"')
    with (v/"render.cfg").open("a") as f:
        f.write("\noffline_bots=16\nbot_native_ai=1\nslide_exit=1\n")
    # Keep the original menu and InitGame. Apply only to actual DeathMatchGame
    # on PM maps, before BeginPlay. Do not create actors by hand or change savegames.
    p=e/"Engine.cpp"
    s=p.read_text()
    s=once(s,'#include "Engine.h"','#include "Engine.h"\n#include "ai62.h"')
    # The Vita upstream may rewrite the InitGame options expression.
    # Insert immediately before the call, independent of its original source.
    load=s.index("void Engine::LoadMap(")
    tail=s[load:]
    import re
    match=re.search(r"(?m)^(\s*)(?:CallEvent|VitaCallEvent)\(GameInfo, EventName::InitGame,",tail)
    if match:
        insert=match.start()
        tail=tail[:insert]+'''
        if(LaunchInfo.IsNerfArenaBlast() && url.Host.empty() &&
           LevelPackage->GetPackageName().ToString().rfind("PM-",0)==0 &&
           GameInfo && GameInfo->IsA("DeathMatchGame")){
            const int requested=std::clamp(VitaConfigInt("offline_bots",16),-1,16);
            if(requested>=0){
                LevelInfo->URL.AddOrReplaceOption("Bots="+std::to_string(requested));
                options=LevelInfo->URL.GetOptions();
            }
        }
'''+tail[insert:]
        s=s[:load]+tail
    else:
        print("B63: InitGame call variant; retain post-InitGame InitialBots property override")
    anchor='if(LevelPackage->GetPackageName().ToString()=="PM-Amateur") {'
    s=once(s,anchor,'''if(LaunchInfo.IsNerfArenaBlast() && url.Host.empty() &&
           LevelPackage->GetPackageName().ToString().rfind("PM-",0)==0 &&
           GameInfo && GameInfo->IsA("DeathMatchGame")){
            const int requested=std::clamp(VitaConfigInt("offline_bots",16),-1,16);
            auto* prop=GameInfo->GetMemberProperty("InitialBots");
            if(requested>=0 && prop && UObject::TryCast<UIntProperty>(prop)){
                GameInfo->SetPropertyFromString("InitialBots",std::to_string(requested));
                NerfSessionLog::Write("AI62","offline_bots_requested="+std::to_string(requested)+
                    " initial_bots="+GameInfo->GetPropertyAsString("InitialBots"),true);
            }else NerfSessionLog::Write("AI62","original bot selection retained; property unavailable or disabled",true);
        }
        '''+anchor)
    s=once(s,"NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs,nerfPaceNow,nerfPaceNow-nerfBeforePace);",'''NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs,nerfPaceNow,nerfPaceNow-nerfBeforePace);
        if(LaunchInfo.IsNerfArenaBlast() && Level && NerfFrameMetrics::frame%120==1){
            unsigned count=0,alive=0;
            for(auto* a:Level->Actors)if(a && !a->bDeleteMe()){
                auto* b=UObject::TryCast<UPawn>(a);
                if(b && b->IsWarBot63()){++count;alive+=b->Health()>0;}
            }
            NerfAI62::bots=alive;
            NerfSessionLog::Write("AI62","[CPU-bound candidate] bots="+std::to_string(count)+
                " alive="+std::to_string(alive)+" nearest_scans="+std::to_string(NerfAI62::scans)+
                " reach_tests="+std::to_string(NerfAI62::traces)+" original_fallbacks="+std::to_string(NerfAI62::fallbacks)+
                " stuck_replans="+std::to_string(NerfAI62::stuck)+" direct_paths="+std::to_string(NerfAI62::direct)+
                " slide_exits="+std::to_string(NerfAI62::slideExit)+" slide_retries="+std::to_string(NerfAI62::slideRetry));
            NerfAI62::scans=NerfAI62::traces=NerfAI62::fallbacks=NerfAI62::stuck=NerfAI62::direct=NerfAI62::slideExit=NerfAI62::slideRetry=0;
        }''')
    # Keep guard against fake travel. Explicit feedback through original
    # player ClientMessage where available, rather than silently doing nothing.
    s=once(s,'LogMessage("PC multiplayer connection is not implemented in this build.");','''LogMessage("PC multiplayer connection is not implemented in this build.");
        if(viewport && viewport->Actor() && FindEventFunction(viewport->Actor(),NameString("ClientMessage"))){
            CallEvent(viewport->Actor(),NameString("ClientMessage"),{ExpressionValue::StringValue("PC game connection unavailable: UE1 replication not implemented.")});
        }''')
    p.write_text(s)
    # Exact WarBots scope, never alter player input or other games.
    p=pawn/"UPawn.h"
    s=once(p.read_text(),'#include "Packages/Engine/Actors/UActor.h"','#include "Packages/Engine/Actors/UActor.h"\n#include "ai62.h"')
    s=once(s,"bool TickMoveTo(const vec3& target);","bool TickMoveTo(const vec3& target);\n    bool NerfBot62();\n    bool IsWarBot63();\n    NerfAI62::Stuck stuck62;\n    float moveDelta62=0.f;\n    int botClass62=-1;")
    p.write_text(s)
    p=pawn/"UPawn_Tick.cpp"
    s=once(p.read_text(),'#include "UPawn.h"','#include "UPawn.h"\n#include "VitaConfig.h"\n#include "Packages/Core/UClass.h"')
    s=once(s,"bool UPawn::TickMoveTo(const vec3& target)\n{",'''bool UPawn::NerfBot62(){
    static const bool enabled=VitaConfigInt("bot_native_ai",1)!=0;
    return enabled && engine->LaunchInfo.IsNerfArenaBlast() && IsWarBot63();
}
bool UPawn::IsWarBot63(){
    if(botClass62<0)botClass62=UObject::GetUClassFullName(this).ToString().rfind("WarBots.",0)==0?1:0;
    return botClass62==1;
}
bool UPawn::TickMoveTo(const vec3& target)
{
    if(NerfBot62() && Physics()==PHYS_Walking && ActorBase()==Level() &&
       DesiredSpeed()>.15f && MoveTimer()>0.f && Health()>0){
        const auto d=target-Location();
        if(dot(d,d)>CollisionRadius()*CollisionRadius()*4.f &&
           stuck62.update(moveDelta62,Location().x,Location().y,target.x,target.y,
               std::max(5.f,CollisionRadius()*.3f))){
            ++NerfAI62::stuck;
            MoveTimer()=-1.f;
            Acceleration()=vec3(0.f);
            return true; // original state machine resumes and decides next route
        }
    }else stuck62.clear();''')
    for signature in ("void UPawn::MoveTo(const vec3& newDestination, float speed)","void UPawn::MoveToward(UActor* newTarget, float speed)","void UPawn::StrafeTo(const vec3& newDestination, const vec3& newFocus)","void UPawn::StrafeFacing(const vec3& newDestination, UActor* newTarget)"):
        s=once(s,signature+"\n{",signature+"\n{\n    stuck62.clear();")
    p.write_text(s)
    edit(pawn/"UPawn_Tick.cpp","void UPawn::Tick(float elapsed)\n{","void UPawn::Tick(float elapsed)\n{\n    moveDelta62=elapsed;")
    p=pawn/"UPawn_Path.cpp"
    s=p.read_text()
    anchor="bool UPawn::MarkReachableNavEndPoints()\n{"
    # Use nearest valid seeds rather than map linked-list order. Existing
    # graph search + dynamic collision remains authoritative. If no seed,
    # original complete search is the fallback (no artificial bot idling).
    s=once(s,anchor,anchor+'''
    if(NerfBot62() && Physics()==PHYS_Walking && ActorBase()==Level() && !PendingTouch()){
        ++NerfAI62::scans;
        NerfAI62::Nearest<UNavigationPoint*,20> candidates(NerfAI62::attempts(NerfAI62::bots));
        const auto origin=Location();
        const bool isPlayer=bIsPlayer();
        unsigned traversed=0;
        for(auto* n=Level()->NavigationPointList();n && traversed<8192;n=n->nextNavigationPoint(),++traversed){
            if(n->bEndPoint())n->bEndPoint()=false;
            if(n->bPlayerOnly()&&!isPlayer)continue;
            const vec3 d=n->Location()-origin;const float distance=dot(d,d);
            if(distance<=1000.f*1000.f)candidates.add(n,distance);
        }
        unsigned found=0;
        for(unsigned i=0;i<candidates.count &&
            found<NerfAI62::seeds(NerfAI62::bots);++i){
            auto* n=candidates.nodes[i].node;
            ++NerfAI62::traces;
            if(ActorReachable(n)){n->bEndPoint()=true;++found;}
        }
        if(found)return true;
        ++NerfAI62::fallbacks;
    }
''')
    s=once(s,"UObject* UPawn::FindPathToward(UObject* anActor, bool singlePath)\n{",'''UObject* UPawn::FindPathToward(UObject* anActor, bool singlePath)
{
    if(NerfBot62() && anActor && anActor==Enemy() && Enemy()->Health()>0 &&
       Physics()==PHYS_Walking && ActorBase()==Level() && !IsInPathSpecialHandling){
        const vec3 d=Enemy()->Location()-Location();
        if(dot(d,d)<600.f*600.f && ActorReachable(Enemy())){
            SetRouteCache({});
            ++NerfAI62::direct;
            return Enemy();
        }
    }''')
    p.write_text(s)
    # Slide transition: consume remaining time with original swept walking
    # once Landed selected walking. Never override script physics or damage.
    p=actors/"UActor_PhysFalling.cpp"
    s=once(p.read_text(),'#include "UActor.h"','#include "UActor.h"\n#include "ai62.h"')
    s=once(s,"float timeLeft = elapsed;",'''float timeLeft = elapsed;
    static const bool exit62=VitaConfigInt("slide_exit",1)!=0;
    auto land62=[&](UActor* floor,const vec3& normal,float remainder){
        const bool sliding=exit62 && slidePawn59 && slide59.recent() &&
            floor==Level() && UObject::TryCast<UPlayerPawn>(this) && normal.z>.7071f;
        if(slidePawn59 && floor==Level() && slide59.recent()){
            const float before=velocity.z;
            velocity.z=slide59.landingZ(before);
            if(velocity.z!=before)NerfSessionLog::Write("SLIDE59","before_z="+std::to_string(before)+" landing_z="+std::to_string(velocity.z));
        }
        slide59.clear();
        PhysLanded(floor,normal);
        if(sliding && !bDeleteMe() && !bJustTeleported() && Physics()==PHYS_Walking){
            ++NerfAI62::slideExit;
            // Remove only the downward velocity; preserve callback changes
            // and use original walking collision rather than teleporting.
            if(velocity.z<0.f)velocity.z=0.f;
            if(remainder>0.0001f)TickWalking(std::min(remainder,elapsed));
        }
    };''')
    start=s.index("if(slidePawn59 && hit.Actor==Level() && slide59.recent()){")
    # Two exact existing B59 landing blocks; replace in order.
    old=s[start:s.index("PhysLanded(hit.Actor, hit.Normal);",start)+len("PhysLanded(hit.Actor, hit.Normal);")]
    if s.count(old)!=2:raise RuntimeError("slide landing anchors")
    s=s.replace(old,"land62(hit.Actor,hit.Normal,NerfAI62::remain(timeLeft,hit.Fraction));",1)
    s=s.replace(old,"land62(hit.Actor,hit.Normal,timeLeft);",1)
    s=once(s,"hit = TryMove(alignedDelta);",'''const vec3 start62=Location();
                        const vec3 slope62=hit.Normal;
                        hit = TryMove(alignedDelta);
                        if(exit62 && slidePawn59 && slide59.recent() && UObject::TryCast<UPlayerPawn>(this) &&
                           !ShouldAbortMovementTick(PHYS_Falling) && !bJustTeleported() &&
                           hit.Actor==Level() && hit.Fraction<.01f &&
                           dot(Location()-start62,Location()-start62)<.01f &&
                           dot(alignedDelta,alignedDelta)>.04f){
                            // A tiny swept separation from the ramp can resolve
                            // the zero-fraction seam; no bypass of world geometry.
                            ++NerfAI62::slideRetry;
                            hit=TryMove(alignedDelta+slope62*.25f);
                        }''')
    p.write_text(s)
    print("B63: offline bot population, nearest nav seeds, direct chase and stuck replan, ramp exit swept recovery; PC browser preserved.")
if __name__=="__main__":main(Path(sys.argv[1]))
