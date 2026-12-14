"""B46: reuse light bounds with retained points and anticipate expensive refreshes."""
from pathlib import Path
import sys
from cortex_a9 import once, edit


def main(root):
    v = root / "vita"
    light = root / "src/engine/SurrealEngine/Light"
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B45" not in s:
            raise RuntimeError(name)
        p.write_text(s.replace("B45-Stability", "B46-FrameTime").replace("B45", "B46"))
    edit(v / "CMakeLists.txt", '"00.45"', '"00.46"')
    with (v / "render.cfg").open("a") as f:
        f.write("\nlight_predict=1\nlight_bounds_cache=1\n")

    p = v / "NerfFrameMetrics.h"
    s = once(p.read_text(), "inline void ReportRender()", """inline unsigned early=0, boundsHits=0, slowActors=0, slowVis=0, slowHud=0, slowNav=0;
inline void ReportRender()""")
    s = once(s, 'NerfSessionLog::Write("STABILITY",line);', '''NerfSessionLog::Write("STABILITY",line);
    std::snprintf(line,sizeof(line),
        "frame=%llu n=120 early_deferred=%u bounds_hits=%u slow_actors=%u slow_vis=%u slow_hud=%u slow_nav=%u",
        U(frame),early,boundsHits,slowActors,slowVis,slowHud,slowNav);
    NerfSessionLog::Write("SLOW_COST",line);
    early=boundsHits=slowActors=slowVis=slowHud=slowNav=0;''')
    p.write_text(once(s, "if (enabled && now-start>=100000)", """if (now-start>33333) {
            slowActors+=actors-prevActors>=5000;
            slowVis+=visibility-prevVis>=5000;
            slowHud+=preRender+renderOverlays+postRender>=8000;
            slowNav+=nav>=6000;
        }
        if (enabled && now-start>=100000)"""))

    edit(light / "LightSystem.h", "bool VitaPointsValid = false;", """bool VitaPointsValid = false;
    NerfScene::LightBounds VitaBounds;
    unsigned VitaRefreshUs=0;""")
    edit(light / "LightmapBuilder.h", "NerfScene::LightBounds bounds;", """NerfScene::LightBounds bounds;
    NerfScene::LightBounds* retained=nullptr;""")
    for ext in ("h", "cpp"):
        edit(light / ("LightmapBuilder." + ext), "const Array<vec3>& keptPoints)",
             "const Array<vec3>& keptPoints, NerfScene::LightBounds* keptBounds)")
    p = light / "LightmapBuilder.cpp"
    s = once(p.read_text(), "    boundsReady = false;", "    retained=nullptr;\n    boundsReady = false;")
    s = once(s, "\tboundsReady = false;", "\tretained=keptBounds;\n\tboundsReady = false;")
    s = once(s, "if (!boundsReady) {", """auto& activeBounds=retained ? *retained : bounds;
    if (!boundsReady && retained && retained->usable) {
        ++NerfFrameMetrics::boundsHits;
        boundsReady=true;
    }
    if (!boundsReady) {""")
    for member in ("build", "usable", "range"):
        s = once(s, "bounds." + member, "activeBounds." + member)
    p.write_text(s)

    p = light / "LightSystem_Light.cpp"
    s = once(p.read_text(), "Builder.VitaSetupKept(model, coords, lightmapIndex, lmtexture->VitaPoints);", """{
                static const bool cacheBounds=VitaConfigInt("light_bounds_cache",1)!=0;
                Builder.VitaSetupKept(model, coords, lightmapIndex, lmtexture->VitaPoints,
                    cacheBounds ? &lmtexture->VitaBounds : nullptr);
            }""")
    s = once(s, "lmtexture->VitaPoints.resize(vitaTexels);", """lmtexture->VitaBounds.usable=false;
                lmtexture->VitaPoints.resize(vitaTexels);""")
    s = once(s, "delay=refreshBudget.delay(r,cacheID,NerfFrameMetrics::frame,",
             """static const bool predict=VitaConfigInt("light_predict",1)!=0;
        delay=refreshBudget.delay(r,cacheID,NerfFrameMetrics::frame,""")
    s = once(s, "NerfFrameMetrics::frameRebuildMs,refreshUs);\n        if (delay) {",
             """NerfFrameMetrics::frameRebuildMs,refreshUs,
                                  predict && !TempDynLightList.empty() ? lmtexture->VitaRefreshUs : 0);
        if (delay) {
            if (!repeated && NerfFrameMetrics::frameRebuildMs*1000.0<refreshUs)
                ++NerfFrameMetrics::early;""")
    p.write_text(once(s, "VitaStats::lightmapRebuildMs += rebuildMs;", """lmtexture->VitaRefreshUs=reusable && !TempDynLightList.empty()
            ? unsigned(std::clamp(rebuildMs*1000.0,0.0,30000.0)) : 0;
        VitaStats::lightmapRebuildMs += rebuildMs;"""))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
