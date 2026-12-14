"""B58: combat endpoint budget, asynchronous immutable BSP rays, lower mesh dispatch threshold."""
from pathlib import Path
import sys
import shutil
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    shutil.copyfile(Path(__file__).with_name("combat58.h"),v/"combat58.h")
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B57" not in s: raise RuntimeError(name)
        p.write_text(s.replace("B57-HudPacing","B58-Combat").replace("B57","B58"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,57)","NerfObsolete(item.d_name,58)")
    edit(v/"CMakeLists.txt",'"00.57"','"00.58"')
    p=v/"render.cfg"
    s=p.read_text()
    for old,new in [
        ("hud_offscreen_tiles=1","hud_offscreen_tiles=0"),
        ("hud_opaque_duplicates=1","hud_opaque_duplicates=0"),
        ("mesh_stream_worker_min=768","mesh_stream_worker_min=384")]:
        s=once(s,old,new)
    p.write_text(s+"\nendpoint_attempt_limit=16\nendpoint_budget_us=3500\nreach_async=1\n")

    # Endpoint flags must still be cleared even after the budget expires.
    # Keep original order, dynamic collision and at least one reachable seed.
    p=e/"Packages/Engine/Actors/Pawn/UPawn_Path.cpp"
    s=once(p.read_text(),'#include "NerfReachBatch.h"','#include "NerfReachBatch.h"\n#include "combat58.h"')
    a=s.index("bool UPawn::MarkReachableNavEndPoints()")
    b=s.index("UObject* UPawn::FindPathToward",a)
    body=s[a:b]
    body=once(body,"NerfFrameMetrics::Scope endpointCost(NerfRouteStage::stats.endpointUs);", """NerfFrameMetrics::Scope endpointCost(NerfRouteStage::stats.endpointUs);
    static const unsigned limit58=unsigned(std::clamp(VitaConfigInt("endpoint_attempt_limit",16),0,128));
    static const unsigned budget58=unsigned(std::clamp(VitaConfigInt("endpoint_budget_us",3500),0,20000));
    const bool limitBot58=!bIsPlayer() && engine->LaunchInfo.IsNerfArenaBlast();
    NerfCombat58::Budget endpoint58(limitBot58?limit58:0,limitBot58?budget58:0,NerfFrameMetrics::Now());
    ++NerfCombat58::stats.scans;""")
    body=once(body,"if (!ActorReachable(navPoint))","""if (!endpoint58.allow(unsigned(endPointsFound),endPointsFound?NerfFrameMetrics::Now():0))continue;
            if (!ActorReachable(navPoint))""")
    body=once(body,"return endPointsFound > 0;","""NerfCombat58::stats.attempts+=endpoint58.attempts;
    NerfCombat58::stats.limited+=endpoint58.stopped;
    return endPointsFound > 0;""")
    p.write_text(s[:a]+body+s[b:])

    # Two independent worker lanes operate on disjoint immutable BSP ray
    # inputs. Engine continues candidate traversal/dynamic collision until
    # a prepared result is needed. Scope joins before any data expires.
    p=v/"NerfReachBatch.h"
    s=once(p.read_text(),'#include "VitaJobs.h"','#include "VitaJobs.h"\n#include "combat58.h"')
    s=once(s,"unsigned count=0;","unsigned count=0;\n    unsigned pending58=0;")
    s=once(s,"~Scope(){if(active==this)active=previous;}","~Scope(){Finish58();if(active==this)active=previous;}")
    a=s.index("        auto work=[](void* ctx,int part){")
    b=s.index("        VitaJobs::Run(work,this,3);",a)
    worker=s[a:b]
    worker=once(worker,"auto work=[](void* ctx,int part){","static void Work58(void* ctx,int part){")
    worker=once(worker,"for(unsigned i=s.count*unsigned(part)/3;i<s.count*unsigned(part+1)/3;++i){", """const unsigned parts=part>=3?2:3;
            const unsigned index=part>=3?unsigned(part-3):unsigned(part);
            for(unsigned i=s.count*index/parts;i<s.count*(index+1)/parts;++i){""")
    worker=once(worker,"        };\n","        }\n")
    s=s[:a]+s[b:]
    s=once(s,"    void Prepare(){",worker+"""
    void Finish58(unsigned mask=3){
        const unsigned join=pending58&mask;
        if(!join)return;
        const auto start=NerfFrameMetrics::Now();
        if(join&1)VitaJobs::FinishLane(VitaJobs::WorldLane);
        if(join&2)VitaJobs::FinishLane(VitaJobs::RouteLane);
        pending58&=~join;
        NerfCombat58::stats.joinUs+=NerfFrameMetrics::Now()-start;
    }
    void Prepare(){""")
    s=once(s,"        VitaJobs::Run(work,this,3);", """        static const bool async58=VitaConfigInt("reach_async",1)!=0;
        if(async58 && Mode()==1 && VitaJobs::NativeLanes()){
            const bool first=VitaJobs::BeginLane(VitaJobs::WorldLane,[](void* ctx,int){Work58(ctx,3);},this);
            if(first)pending58|=1;
            const bool second=VitaJobs::BeginLane(VitaJobs::RouteLane,[](void* ctx,int){Work58(ctx,4);},this);
            if(second)pending58|=2;
            if(!first)Work58(this,3);
            if(!second)Work58(this,4);
            NerfCombat58::stats.asyncBatches+=pending58!=0;
            NerfCombat58::stats.asyncJobs+=unsigned(first)+unsigned(second);
        }else VitaJobs::Run(Work58,this,3);""")
    s=once(s,"const auto* s=active;","auto* s=active;")
    s=once(s,"if(r.valid && SamePoint(r.to,to)){","""if(!SamePoint(r.to,to))continue;
        s->Finish58(NerfCombat58::LaneMask(i,s->count));
        if(r.valid){""")
    p.write_text(s)

    # The old cutoffs never rejected a single tile in 670818 requests.
    # Keep the successful numeric geometry cache; remove unused checks
    # by default, but preserve explicit opt-in for other maps.
    p=v/"VitaRenderDevice.cpp"
    s=once(p.read_text(),'VitaConfigInt("hud_offscreen_tiles",1)','VitaConfigInt("hud_offscreen_tiles",0)')
    s=once(s,'VitaConfigInt("hud_opaque_duplicates",1)','VitaConfigInt("hud_opaque_duplicates",0)')
    s=once(s,"const auto reachStats=NerfReachBatch::stats;", """const auto combat=NerfCombat58::stats;
            NerfCombat58::stats={};
            NerfSessionLog::Write("COMBAT58","scans="+std::to_string(combat.scans)+
                " attempts="+std::to_string(combat.attempts)+" limited="+std::to_string(combat.limited)+
                " async_batches="+std::to_string(combat.asyncBatches)+" async_jobs="+std::to_string(combat.asyncJobs)+
                " join_us="+std::to_string(combat.joinUs));
            const auto reachStats=NerfReachBatch::stats;""")
    p.write_text(s)
    print("B58: bot endpoint budget, lazy two-lane BSP preparation, smaller mesh work units, unused HUD gates disabled.")
if __name__=="__main__":main(Path(sys.argv[1]))
