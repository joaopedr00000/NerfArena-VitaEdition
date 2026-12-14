"""B56: bounded aggressive walking, independent worker lanes and GL memory reuse."""
from pathlib import Path
import sys
import shutil
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    shutil.copyfile(Path(__file__).with_name("arena56.h"),v/"arena56.h")
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B55" not in s: raise RuntimeError(name)
        p.write_text(s.replace("B55-Walk","B56-Aggressive").replace("B55","B56"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,55)","NerfObsolete(item.d_name,56)")
    edit(v/"CMakeLists.txt",'"00.55"','"00.56"')
    p=v/"render.cfg"
    s=p.read_text()
    for old,new in [
        ("native_lanes=0","native_lanes=1"),
        ("collision_job_min_us=100","collision_job_min_us=65"),
        ("inventory_worker_min_edges=768","inventory_worker_min_edges=512")]:
        s=once(s,old,new)
    p.write_text(s+"\nbot_coarse_walk=1\nbot_walk_iterations=3\n")
    # The existing lane implementation owns numeric route snapshots and
    # static BSP queries; main-thread dynamic hits and script events remain
    # serial. Existing scheduler pins workers to USER_1/2 and joins before
    # returning stack contexts. Enable its guarded independent queues.
    edit(v/"VitaJobs.h",'VitaConfigInt("native_lanes",0)','VitaConfigInt("native_lanes",1)')
    # A nested route may enter while the dedicated lane is occupied but
    # asyncActive is false. Treat that as busy, not a failed submission.
    p=e/"Packages/Engine/Actors/Pawn/UPawn_Path.cpp"
    s=once(p.read_text(),'VitaConfigInt("inventory_worker_min_edges",768)','VitaConfigInt("inventory_worker_min_edges",512)')
    s=once(s,"if(!worker)++NerfRouteStage::stats.workerOff;","const bool routeBusy=VitaJobs::asyncActive || (VitaJobs::NativeLanes() && !VitaJobs::LaneFree(VitaJobs::RouteLane));\n        if(!worker)++NerfRouteStage::stats.workerOff;")
    s=once(s,"else if(VitaJobs::asyncActive)++NerfRouteStage::stats.busy;","else if(routeBusy)++NerfRouteStage::stats.busy;")
    s=once(s,"if(worker && edges.size()>=minimum && !VitaJobs::asyncActive){","if(worker && edges.size()>=minimum && !routeBusy){")
    p.write_text(s)
    edit(e/"Collision/TopLevel/TraceTest.cpp",'VitaConfigInt("collision_job_min_us",100)','VitaConfigInt("collision_job_min_us",65)')


    # Up to 30ms only for grounded non-player pawns without pending touches.
    # Re-evaluate before each substep; jumping, falling, movers and players
    # retain the original 20ms. Preserve elapsed time, contacts and rotation.
    actors=e/"Packages/Engine/Actors"
    edit(actors/"UActor.h","void TickPhysics(float elapsed);","void TickPhysics(float elapsed);\n    bool NerfCoarseWalk56();")
    p=actors/"UActor_Phys.cpp"
    s=once(p.read_text(),"void UActor::TickPhysics(float elapsed)\n{", """bool UActor::NerfCoarseWalk56()
{
    static const bool enabled=VitaConfigInt("bot_coarse_walk",1)!=0;
    return enabled && engine->LaunchInfo.IsNerfArenaBlast() && !LadderMode &&
        ActorBase()==Level() && !PendingTouch() && !bJustTeleported() &&
        UObject::TryCast<UPawn>(this) && !UObject::TryCast<UPlayerPawn>(this);
}
void UActor::TickPhysics(float elapsed)
{""")
    s=once(s,"""for (float timeLeft = elapsed; timeLeft > 0.0f && !bDeleteMe(); timeLeft -= 0.02f)
	{
		float physTimeElapsed = std::min(timeLeft, 0.02f);
		int mode = Physics();""","""for (float timeLeft = elapsed; timeLeft > 0.0f && !bDeleteMe(); )
    {
        int mode=Physics();
        const float step=mode==PHYS_Walking && NerfCoarseWalk56() ? 0.03f : 0.02f;
        const float physTimeElapsed=std::min(timeLeft,step);
        timeLeft-=step;""")
    p.write_text(s)
    p=actors/"UActor_PhysWalking.cpp"
    # Insert into the existing B55 loop, independent of the pinned
    # KnowWonder iteration syntax. Keep its original upper bound.
    s=once(p.read_text(),"NerfSweep52::Retry<UActor> retry;", """NerfSweep52::Retry<UActor> retry;
    static const int botIterations=std::clamp(VitaConfigInt("bot_walk_iterations",3),2,5);
    const int iterations=(!player && engine->LaunchInfo.IsNerfArenaBlast()) ? botIterations : 5;""")
    s=once(s,"++NerfFrameMetrics::walkAttempts;", """if(iteration>=iterations) break;
            ++NerfFrameMetrics::walkAttempts;""")
    s=once(s,"NerfFrameMetrics::walkRetries+=4-iteration;","NerfFrameMetrics::walkRetries+=iterations-1-iteration;")
    p.write_text(s)

    # Keep bounded oversized allocations per recording slot. Regular
    # 256KiB arenas and the two-slot ownership/WaitIdle protocol stay intact.
    p=v/"VitaGLQueue.h"
    s=once(p.read_text(),"#include <vector>",'#include <vector>\n#include "arena56.h"')
    # Reset contains the same free loop as the destructor; replace the
    # more specific block first to keep the single-anchor checks.
    s=once(s,"""			for (uint8_t* p : bigBlocks)
				std::free(p);
			bigBlocks.clear();""","            bigBlocks.Reset();")
    s=once(s,"""			for (uint8_t* p : bigBlocks)
				std::free(p);""","")
    s=once(s,"""				uint8_t* p = (uint8_t*)std::malloc(bytes);
				if (!p)
					throw std::bad_alloc();
				bigBlocks.push_back(p);
				return p;""","""                return bigBlocks.Alloc(bytes);""")
    s=once(s,"std::vector<uint8_t*> bigBlocks;","NerfArena56::Large bigBlocks;")
    p.write_text(s)
    print("B56: independent collision/route lanes; bounded bot walking; retained GL arena; indexed first draw.")
if __name__=="__main__":main(Path(sys.argv[1]))
