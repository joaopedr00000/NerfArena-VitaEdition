"""Bound lightmap bursts and recover interrupted graphics trials at map changes."""
from pathlib import Path
import shutil
import sys
from cortex_a9 import once, edit


def main(root):
    v = root / "vita"
    light = root / "src/engine/SurrealEngine/Light"
    shutil.copyfile(Path(__file__).with_name("stability.h"), v / "stability.h")
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B44" not in s:
            raise RuntimeError(name)
        p.write_text(s.replace("B44-FrameTime", "B45-Stability").replace("B44", "B45"))
    edit(v / "CMakeLists.txt", '"00.44"', '"00.45"')
    with (v / "render.cfg").open("a") as f:
        f.write("\nlight_refresh_us=3500\ngraphics_recovery_map=1\n")

    p = v / "NerfFrameMetrics.h"
    s = once(p.read_text(), "inline double frameRebuildMs=0;", """inline double frameRebuildMs=0;
inline unsigned delayed=0, firstBuilds=0, hotBuilds=0, over50=0, over100=0, slowLight=0;
inline double maxBuildMs=0, maxLightMs=0;""")
    s = once(s, 'NerfSessionLog::Write("RENDER_COST",line);', '''NerfSessionLog::Write("RENDER_COST",line);
    std::snprintf(line,sizeof(line),
        "frame=%llu n=120 over_50000=%u over_100000=%u slow_with_light=%u "
        "delayed=%u first_builds=%u refreshes=%u max_build_us=%llu max_light_us=%llu",
        U(frame),over50,over100,slowLight,delayed,firstBuilds,hotBuilds,
        U(maxBuildMs*1000.0+0.5),U(maxLightMs*1000.0+0.5));
    NerfSessionLog::Write("STABILITY",line);
    delayed=firstBuilds=hotBuilds=over50=over100=slowLight=0;
    maxBuildMs=maxLightMs=0;''')
    s = once(s, "static NerfFrameWindow window;", """static NerfFrameWindow window;
        over50+=now-start>50000;
        over100+=now-start>100000;
        slowLight+=now-start>33333 && frameRebuildMs>=5.0;
        maxLightMs=std::max(maxLightMs,frameRebuildMs);""")
    p.write_text(s)

    p = light / "LightSystem.h"
    edit(p, "#pragma once", '#pragma once\n#include "stability.h"')
    edit(p, "int LastStaticUpdate = -1;", """int LastStaticUpdate = -1;
    NerfStability::Refresh refresh;""")
    edit(p, "LightmapBuilder Builder;", """LightmapBuilder Builder;
    NerfStability::Budget refreshBudget;""")
    p = light / "LightSystem_Light.cpp"
    s = once(p.read_text(), "if (!lmtexture || lmtexture->LastStaticUpdate != lastStaticUpdate || lmtexture->LastDynamicUpdate != lastDynamicUpdate)", """const bool dirty=!lmtexture || lmtexture->LastStaticUpdate!=lastStaticUpdate ||
        lmtexture->LastDynamicUpdate!=lastDynamicUpdate;
    static const int refreshUs=std::clamp(VitaConfigInt("light_refresh_us",3500),0,30000);
    const bool reusable=lmtexture && !dynamicMover && model==engine->Level->Model &&
        lmtexture->Mip.Width==lmindex.UClamp && lmtexture->Mip.Height==lmindex.VClamp &&
        lmtexture->StaticLightColors.size()==size_t(lmindex.UClamp)*lmindex.VClamp;
    bool delay=false;
    if (dirty && reusable && refreshUs) {
        auto& r=lmtexture->refresh;
        const bool repeated=r.skippedAt==NerfFrameMetrics::frame;
        delay=refreshBudget.delay(r,cacheID,NerfFrameMetrics::frame,
                                  NerfFrameMetrics::frameRebuildMs,refreshUs);
        if (delay) {
            // Dynamic membership may already have changed. Keep a dirty
            // sentinel, never acknowledge the new list until rebuilt.
            lmtexture->LastDynamicUpdate=-101;
            if(!repeated) ++NerfFrameMetrics::delayed;
        }
    }
    if (dirty && !delay)""")
    s = once(s, "engine->render->Stats.LightmapsUpdated++;", """if (lmtexture) { lmtexture->refresh={}; ++NerfFrameMetrics::hotBuilds; }
        else ++NerfFrameMetrics::firstBuilds;
        engine->render->Stats.LightmapsUpdated++;""")
    # A newly visible surface still receives its complete baked lighting.
    # Only the extra dynamic pass can be deferred on a cold build.
    s = once(s, "Builder.AddDynamicLights(model, lightmapIndex, TempDynLightList);",
             """const bool bakedOnly=!reusable && !dynamicMover && refreshUs &&
            model==engine->Level->Model && !TempDynLightList.empty() &&
            lmtexture->StaticLightColors.size()==size_t(Builder.Width())*Builder.Height() &&
            refreshBudget.delay(lmtexture->refresh,cacheID,NerfFrameMetrics::frame,
                                NerfFrameMetrics::frameRebuildMs,refreshUs);
        if (bakedOnly) ++NerfFrameMetrics::delayed;
        else Builder.AddDynamicLights(model, lightmapIndex, TempDynLightList);""")
    s = once(s, "lmtexture->LastDynamicUpdate = lastDynamicUpdate;",
             "lmtexture->LastDynamicUpdate = bakedOnly ? -101 : lastDynamicUpdate;")
    s = once(s, "NerfFrameMetrics::frameRebuildMs += rebuildMs;", """NerfFrameMetrics::frameRebuildMs += rebuildMs;
        NerfFrameMetrics::maxBuildMs=std::max(NerfFrameMetrics::maxBuildMs,rebuildMs);""")
    p.write_text(s)

    edit(v/"VitaRenderDevice.h", "bool NerfInitShader();", "bool NerfInitShader();\n    void NerfStartQueue();")
    p = v / "VitaRenderDevice.cpp"
    s = once(p.read_text(), '#include "NerfFrameMetrics.h"', '''#include "NerfFrameMetrics.h"
#include "VitaLevelEpoch.h"
#include "stability.h"
static NerfStability::Recovery nerfResume;''')
    s = once(s, 'if(settings.glThread) {\n        if(FILE* previous=', '''NerfStartQueue();
}

void VitaRenderDevice::NerfStartQueue()
{
    if(settings.glThread) {
        if(FILE* previous=''')
    s = once(s, 'nerfShaderRecovery=false;\n            }', '''nerfShaderRecovery=false;
                if(rc==0) nerfResume.confirmed(true,vitaLevelEpoch);
            }''')
    s = once(s, 'nerfWorkloadRecovery=false;\n    }', '''nerfWorkloadRecovery=false;
        if(cleared==0) nerfResume.confirmed(false,vitaLevelEpoch);
    }
    // Only at a level boundary after the guarded serial recovery has
    // completed. Reuse normal startup, including both persistent markers.
    static const bool resumeOnMap=VitaConfigInt("graphics_recovery_map",1)!=0;
    if(resumeOnMap && nerfResume.ready(vitaLevelEpoch,nerfShaderRecovery || nerfWorkloadRecovery,
                                      nerfDrawFailed.load(std::memory_order_acquire))) {
        gl->WaitIdle();
        gl->RunNow([](){glFinish();});
        nerfGoodFrames=0;
        if(nerfResume.shader && !nerfProgram && !nerfTrialStarted) {
            nerfShaderTried=nerfShaderFailed=false;
            NerfInitShader();
        }
        if(nerfResume.queue && !gl->Threaded() && !nerfWorkloadTrial && !nerfShaderFailed) {
            settings.glThread=true;
            NerfStartQueue();
        }
        NerfSessionLog::Write("GRAPHICS_RECOVERY",
            "map_change shader="+std::to_string(nerfProgram!=0 && !nerfShaderFailed)+
            " threaded="+std::to_string(gl->Threaded()),true);
    }''')
    p.write_text(s)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
