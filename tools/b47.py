"""B47: prevent whole-package promotion in gameplay and streamline BSP clipping."""
from pathlib import Path
import sys
from cortex_a9 import once, edit


def main(root):
    v = root / "vita"
    e = root / "src/engine/SurrealEngine"
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B46" not in s:
            raise RuntimeError(name)
        p.write_text(s.replace("B46-FrameTime", "B47-Visibility").replace("B46", "B47"))
    edit(v / "CMakeLists.txt", '"00.46"', '"00.47"')
    with (v / "render.cfg").open("a") as f:
        f.write("\ngameplay_block_reads=1\nclip_fast_inside=1\n")

    p = v / "NerfFrameMetrics.h"
    s = once(p.read_text(), "inline void ReportRender()", """inline unsigned gameplayDepth=0, gameplaySkipped=0, slowTick=0;
struct GameplayScope {
    GameplayScope() { ++gameplayDepth; }
    ~GameplayScope() { --gameplayDepth; }
};
inline void ReportRender()""")
    s = once(s, 'slow_nav=%u",', 'slow_nav=%u slow_tick=%u gameplay_skipped=%u",')
    s = once(s, "slowVis,slowHud,slowNav);", "slowVis,slowHud,slowNav,slowTick,gameplaySkipped);")
    s = once(s, "slowHud=slowNav=0;", "slowHud=slowNav=slowTick=gameplaySkipped=0;")
    p.write_text(once(s, "slowNav+=nav>=6000;", "slowNav+=nav>=6000;\n            slowTick+=tick>=8000;"))
    for phase in ("tick", "draw", "audio"):
        marker = "NerfFrameMetrics::Scope perf(NerfFrameMetrics::" + phase + ");"
        edit(e / "Engine.cpp", marker, "NerfFrameMetrics::GameplayScope gameplay; " + marker)
    edit(e / "Utils/File.cpp", "if (bounded && NerfHudWarm::active && length > 128 * 1024) {",
         """static const bool gameplay = VitaConfigInt("gameplay_block_reads",1) != 0;
        if (gameplay && NerfFrameMetrics::gameplayDepth && length > 128 * 1024 &&
            !(bounded && NerfHudWarm::active)) {
            ++NerfFrameMetrics::gameplaySkipped;
            return false;
        }
        if (bounded && NerfHudWarm::active && length > 128 * 1024) {""")

    # Do not build a second list of point IDs when the projected-point cache is off.
    p = e / "Render/VisibleFrame.cpp"
    s = once(p.read_text(), "int vitaIdx[32];\n\t\t\tif (numverts <= 32)", """int vitaIdx[32];
            static const bool usePointIds=VitaConfigInt("point_cache",0)!=0;
            if (usePointIds && numverts <= 32)""")
    p.write_text(once(s, "Clipper.VitaSetPointIndex(nullptr);", "if (usePointIds) Clipper.VitaSetPointIndex(nullptr);"))

    p = v / "VitaClipperPolygon.h"
    s = once(p.read_text(), "const int* pointIndex = pointCache ? VitaPointIndex : nullptr;", """const int* pointIndex = pointCache ? VitaPointIndex : nullptr;
    static const bool fastInside=VitaConfigInt("clip_fast_inside",1)!=0;
    int firstPlane=0;
    if (fastInside && !pointIndex && mainPlane) {
        // Find the earliest violated plane during projection. After any cut,
        // check all remaining planes in the original order, including new vertices.
        firstPlane=5;
        for (int i=0;i<n;++i) {
            const auto& v=vertices[i];
            const vec4 q=VitaMulPoint(WorldToProjection,v.x,v.y,v.z);
            bufferA[i].position=q;
            bufferA[i].clipDistance=1.f;
            if (q.x+q.w<0.f) firstPlane=0;
            else if (q.w-q.x<0.f) firstPlane=std::min(firstPlane,1);
            else if (q.y+q.w<0.f) firstPlane=std::min(firstPlane,2);
            else if (q.w-q.y<0.f) firstPlane=std::min(firstPlane,3);
            else if (q.z+q.w<0.f) firstPlane=std::min(firstPlane,4);
        }
    } else""")
    p.write_text(once(s, "for (int plane = 0; plane < (mainPlane ? 5 : 6); plane++)",
                      "for (int plane = firstPlane; plane < (mainPlane ? 5 : 6); plane++)"))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
