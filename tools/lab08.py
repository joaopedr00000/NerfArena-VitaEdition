"""Build isolated LAB08 on top of production B43."""
from pathlib import Path
import shutil
import sys
from cortex_a9 import once

def edit(p,a,b): p.write_text(once(p.read_text(),a,b))
def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    for name in ("NerfLab08Plan.h","NerfLabRunner.h","NerfLabPilot.h"):
        shutil.copyfile(Path(__file__).with_name(name),v/name)
    p=v/"CMakeLists.txt"
    edit(p,'"NERF00001"','"NERFLAB08"')
    edit(p,'"Nerf Arena Blast"','"Nerf LAB08"')
    edit(p,'"00.43"','"01.08"')
    for p in (v/"CMakeLists.txt",v/"vita_main.cpp",v/"VitaConfig.h",v/"VitaRenderDevice.cpp",v/"NerfSessionLog.h"):
        s=p.read_text().replace("ux0:data/nerfvita","ux0:data/nerflab").replace("render-B43.cfg","render-LAB08.cfg").replace("nerf-B43","nerf-lab08").replace("B43-RenderWorkers","LAB08-B43")
        p.write_text(s)
    p=v/"vita_main.cpp"
    edit(p,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfLab08Plan.h"')
    edit(p,"int main(int, char**)\n{","int main(int, char**)\n{\n    NerfLab08::boot=sceKernelGetSystemTimeWide();")
    p=v/"render.cfg"
    edit(p,"benchmark_bots=-1","benchmark_bots=4")
    with p.open("a") as f:f.write("\nlab_autorun=1\nlab_pilot=1\n")
    p=v/"mesh_stream.h"
    edit(p,'#include "mesh_work_stats.h"','#include "mesh_work_stats.h"\n#include "NerfLab08Plan.h"')
    edit(p,'static const bool parallel=VitaConfigInt("mesh_stream_workers",1)!=0;',
        'static const bool baseParallel=VitaConfigInt("mesh_stream_workers",1)!=0;\n    const bool parallel=NerfLab08::Mesh(baseParallel);')
    edit(p,'static const unsigned threshold=unsigned(std::clamp(VitaConfigInt("mesh_stream_worker_min",384),128,2000));',
        'static const unsigned baseThreshold=unsigned(std::clamp(VitaConfigInt("mesh_stream_worker_min",384),128,2000));\n    const unsigned threshold=NerfLab08::MeshMin(baseThreshold);')
    p=v/"VitaClipBits.h"
    edit(p,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfLab08Plan.h"')
    edit(p,'fastRows=enabled;','fastRows=NerfLab08::Clip(enabled);')
    p=e/"Collision/TopLevel/TraceTest.cpp"
    edit(p,'#include "NerfReachBatch.h"','#include "NerfReachBatch.h"\n#include "NerfLab08Plan.h"')
    edit(p,'const size_t ways=4;','const bool direct=NerfLab08::NavDirect();\n            const size_t ways=direct?1:4;')
    edit(p,'const size_t base=(hash%(staticCache.size()/ways))*ways;\n            entry=&staticCache[base+((hash>>16)&3u)];',
        'const size_t base=direct?hash%256:(hash%(staticCache.size()/ways))*ways;\n            entry=&staticCache[base+(direct?0:((hash>>16)&3u))];')
    p=e/"Light/LightEffect.cpp"
    edit(p,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfLab08Plan.h"')
    edit(p,'static const int minimum=std::clamp(VitaConfigInt("light_job_min_texels",768),256,8192);',
        'static const int baseMinimum=std::clamp(VitaConfigInt("light_job_min_texels",768),256,8192);\n    const int minimum=NerfLab08::Light(baseMinimum);')
    p=e/"Light/LightmapBuilder.cpp"
    edit(p,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfLab08Plan.h"')
    edit(p,'static const int threshold=std::clamp(VitaConfigInt("light_accumulate_min_texels",4096),1024,32768);',
        'static const int baseThreshold=std::clamp(VitaConfigInt("light_accumulate_min_texels",4096),1024,32768);\n    const int threshold=NerfLab08::Accumulate(baseThreshold);')
    p=e/"Engine.cpp"
    edit(p,'#include "NerfHudWarm.h"','#include "NerfHudWarm.h"\n#include "NerfLabRunner.h"\n#include "NerfLabPilot.h"')
    # Begin receives the B43 clock/pacing arguments. Match its call, not
    # the older two-argument signature.
    s=p.read_text()
    anchor='        NerfFrameMetrics::Begin('
    if s.count(anchor)!=1:raise RuntimeError("frame begin")
    s=s.replace(anchor,'''        NerfLab::MotionData=NerfLabPilot::Snapshot;
        if(!NerfLab::Step(LevelPackage && LevelPackage->GetPackageName().ToString()=="PM-Amateur",[&](){
            ClientTravelInfo.TravelType=ETravelType::TRAVEL_Absolute;
            LoadMap(UnrealURL("PM-Amateur.nrf?Game=NerfI.DeathMatchGame?Name=Player1?Class=NerfKids.Ted?team=0?Difficulty=1"),{});
            LoginPlayer();
            CalcTimeElapsed();
            nerfPreviousFrameStart=NerfFrameMetrics::Now();
        })){quit=true;break;}
'''+anchor,1)
    p.write_text(s)
    edit(p,'                NerfSessionLog::Write("BENCH","frame="+std::to_string(NerfFrameMetrics::frame)+',
        '                NerfLab::ObserveBots(warBots);\n                NerfSessionLog::Write("BENCH","frame="+std::to_string(NerfFrameMetrics::frame)+')
    edit(p,'{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::input); UpdateInput(realTimeElapsed); }',
        '''{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::input);
            UpdateInput(realTimeElapsed);
            if(NerfLabPilot::Active() && LevelPackage &&
                LevelPackage->GetPackageName().ToString()=="PM-Amateur" && viewport->Actor()){
                auto* pawn=viewport->Actor();
                auto out=NerfLabPilot::Step(pawn,LevelInfo,realTimeElapsed);
                pawn->aBaseY()=out.forward;
                pawn->aStrafe()=out.strafe;
                if(pawn->HasProperty("aMouseX"))pawn->SetFloat("aMouseX",out.mouseX);
                if(pawn->HasProperty("aMouseY"))pawn->SetFloat("aMouseY",out.mouseY);
                if(NerfLabPilot::pilot.yawStill>90)pawn->aTurn()=out.mouseX;
                pawn->bFire()=out.fire||out.respawn?1:0;
                if(out.fire||out.respawn)ExecCommand({"Fire"});
                if(out.jump)ExecCommand({"Jump"});
            }
        }''')
    # Explicit input settings override old persisted LAB08 render config.
    s=p.read_text()
    s=s.replace('static const int requested=VitaConfigInt("benchmark_bots",-1);','const int requested=4;')
    p.write_text(s)
    print("LAB08: eight profiles, 20s warmup and 90s measurement each, absolute 1140s frame-boundary cap.")
if __name__=="__main__": main(Path(sys.argv[1]))
