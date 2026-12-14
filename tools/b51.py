"""B51: reuse mesh topology, project indexed BSP corners and pack lightmaps."""
from pathlib import Path
import sys
from cortex_a9 import edit, once


def main(root):
    v = root / "vita"
    e = root / "src/engine/SurrealEngine"
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B50" not in s:
            raise RuntimeError(name)
        p.write_text(s.replace("B50-Hotpath", "B51-Engine").replace("B50", "B51"))
    edit(v / "vita_main.cpp", "NerfObsolete(item.d_name,50)", "NerfObsolete(item.d_name,51)")
    edit(v / "CMakeLists.txt", '"00.50"', '"00.51"')
    with (v / "render.cfg").open("a") as f:
        f.write("\nmesh_topology=1\nbsp_indexed=1\nlight_pack_neon=1\nground_single_trace=1\n")

    mesh = e / "Packages/Engine/Resources/Mesh"
    edit(mesh / "UMesh.h", "size_t lastSeq=0;", "size_t lastSeq=0;\n    uint32_t topologyId=0;")
    edit(mesh / "UMesh.cpp", '#include "UMesh.h"', '#include "UMesh.h"\n#include <atomic>')
    # ULodMesh::Load calls UMesh::Load. Distinguish the two face arrays.
    edit(mesh / "UMesh.cpp", "UPrimitive::Load(stream);", """UPrimitive::Load(stream);
    static std::atomic<uint32_t> serial{1};
    topologyId=serial.fetch_add(1,std::memory_order_relaxed);""")
    p = e / "Render/VisibleMesh.cpp"
    s = p.read_text()
    marker = "*mesh, vertexOffsets, uscale, vscale, streamAvailable);"
    if s.count(marker)!=2 or s.count("bool streamAvailable = stream && renderFast;")!=2:
        raise RuntimeError("mesh path mismatch")
    s = s.replace("bool streamAvailable = stream && renderFast;", """bool streamAvailable = stream && renderFast;
    static const bool cacheTopology=VitaConfigInt("mesh_topology",1)!=0;""")
    for key in ("mesh->topologyId*2u", "mesh->topologyId*2u+1u"):
        s = s.replace(marker, marker[:-2]+",\n                        cacheTopology && mesh->topologyId ? "+key+" : 0u);",1)
    p.write_text(s)
    edit(v / "VitaRenderDevice.cpp", "std::to_string(NerfMeshWork::stats.workerJobs));",
         """std::to_string(NerfMeshWork::stats.workerJobs)+
                " topology_hits="+std::to_string(NerfMeshWork::stats.topologyHits)+
                " topology_tris="+std::to_string(NerfMeshWork::stats.topologyTris));""")

    # The clipper consumes BSP indices synchronously in both visibility walks.
    # Portals, reversed winding and the triangle fallback still need positions.
    render = e / "Render"
    (v / "NerfClipOptions.h").write_text("""#pragma once
struct NerfClipOptions {
    bool indexed=VitaConfigInt("bsp_indexed",1)!=0;
    bool cache=VitaConfigInt("point_cache",0)!=0;
    bool verify=VitaConfigInt("point_cache_check",0)!=0;
    bool inside=VitaConfigInt("clip_fast_inside",1)!=0;
    bool check=VitaConfigInt("clip_check",0)!=0;
};
inline const NerfClipOptions& NerfClipSettings() {
    static const NerfClipOptions options{};
    return options;
}
""")
    p = render / "BspClipper.h"
    s = once(p.read_text(), "class BBox;", 'class BBox;\nclass BspVert;\n#include "NerfClipOptions.h"')
    for name in ("CheckSurface", "VitaCheckPolygon"):
        sig = f"bool {name}(const vec3* vertices, uint32_t count, bool solid"
        s = once(s, sig + ");", sig + ", const BspVert* corners=nullptr);")
    p.write_text(s)
    p = render / "BspClipper.cpp"
    s = once(p.read_text(), '#include "VitaClipperPolygon.h"',
             '#include "Packages/Engine/Resources/Level/UModel.h"\n#include "VitaClipperPolygon.h"')
    sig = "bool BspClipper::CheckSurface(const vec3* vertices, uint32_t count, bool solid"
    s = once(s, sig + ")", sig + ", const BspVert* corners)")
    p.write_text(once(s, "return VitaCheckPolygon(vertices, count, solid);",
                      "return VitaCheckPolygon(vertices, count, solid, corners);"))
    sig = "VitaViewCheckSurface(BspNode* node, const vec3* points, int numverts, bool solid"
    edit(render / "VisibleFrame.h", sig + ")", sig + ", const BspVert* corners)")
    p = v / "VitaViewReplay.inc"
    s = once(p.read_text(), sig + ")", sig + ", const BspVert* corners)")
    if s.count("Clipper.CheckSurface(points, numverts, solid)") != 2:
        raise RuntimeError("view replay paths changed")
    p.write_text(s.replace("Clipper.CheckSurface(points, numverts, solid)",
                           "Clipper.CheckSurface(points, numverts, solid, corners)"))
    p = render / "VisibleFrame.cpp"
    s = once(p.read_text(), "vec3* points = engine->render->GetTempVertexBuffer(numverts);",
             """const bool direct=NerfClipSettings().indexed && !VitaReplay && !MirrorFlag && numverts<=32 &&
        !(PolyFlags & (PF_Portal|PF_Mirrored|PF_FakeBackdrop)) && VitaClipperPolygons();
    vec3* points=direct ? model->Points.data() : engine->render->GetTempVertexBuffer(numverts);""")
    s = once(s, "if (VitaReplay)\n\t{\n\t}\n\telse\n#endif\n\tif (MirrorFlag)",
             "if (VitaReplay || direct)\n\t{\n\t}\n\telse\n#endif\n\tif (MirrorFlag)")
    s = once(s, 'static const bool usePointIds=VitaConfigInt("point_cache",0)!=0;',
             'const bool usePointIds=NerfClipSettings().cache;')
    call = "VitaViewCheckSurface(node, points, numverts, (PolyFlags & PF_NoOcclude) == 0"
    p.write_text(once(s, call + ");", call + ", direct ? v : nullptr);"))

    # Vita workers are kernel threads. Initialize the shared immutable settings
    # on the engine thread before dispatch, avoiding concurrent static guards.
    p = v / "VitaParallelVis.inc"
    s = once(p.read_text(), "bool mirror = false;", "bool mirror = false, indexed = false;")
    s = once(s, "c.mirror = MirrorFlag;", """c.mirror = MirrorFlag;
    c.indexed = NerfClipSettings().indexed && VitaClipperPolygons() && !c.mirror;""")
    s = once(s, "if (c.mirror)", """if (c.indexed && numverts<=32 && !(PolyFlags & (PF_Portal|PF_Mirrored|PF_FakeBackdrop)))
        {
            s.surf[n] = s.clipper.CheckSurface(model->Points.data(), numverts,
                (PolyFlags & PF_NoOcclude)==0, v) ? SurfVisible : SurfHidden;
            return;
        }
        if (c.mirror)""")
    p.write_text(s)
    p = v / "VitaClipperPolygon.h"
    sig = "bool BspClipper::VitaCheckPolygon(const vec3* vertices, uint32_t count, bool solid"
    s = once(p.read_text(), sig + ")", sig + ", const BspVert* corners)")
    s = s.replace("vertices[i]", "corner(i)")
    s = once(s, "int n = (int)count;", """int n = (int)count;
    const auto& options=NerfClipSettings();
    const auto corner=[&](int i)->const vec3& {
        return vertices[corners ? corners[i].Vertex : i];
    };""")
    for old, new in (
        ('static const bool pointCache = VitaConfigInt("point_cache", 0) != 0;', 'const bool pointCache=options.cache;'),
        ('static const bool pointCheck = VitaConfigInt("point_cache_check", 0) != 0;', 'const bool pointCheck=options.verify;'),
        ('static const bool fastInside=VitaConfigInt("clip_fast_inside",1)!=0;', 'const bool fastInside=options.inside;'),
        ('static const bool check = VitaConfigInt("clip_check", 0) != 0;', 'const bool check=options.check;'),
    ):
        s = once(s, old, new)
    p.write_text(s)

    p = e / "Light/LightSystem_Light.cpp"
    s = once(p.read_text(), '#include "LightSystem.h"', '''#include "LightSystem.h"
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
#include <arm_neon.h>
#endif''')
    s = once(s, "int count = lmmip.Width * lmmip.Height;\n\t\tfor (int i = 0; i < count; i++)",
             """int count = lmmip.Width * lmmip.Height;
        int i=0;
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
        static const bool pack=VitaConfigInt("light_pack_neon",1)!=0;
        if (pack && sizeof(vec3)==3*sizeof(float) && sizeof(vec4)==4*sizeof(float)) {
            const auto one=vdupq_n_f32(1.f);
            for (;i+4<=count;i+=4) {
                const auto rgb=vld3q_f32(&src[i].r);
                float32x4x4_t rgba;
                for (int c=0;c<3;++c)
                    rgba.val[c]=vbslq_f32(vcgtq_f32(rgb.val[c],one),one,rgb.val[c]);
                rgba.val[3]=one;
                vst4q_f32(&dest[i].r,rgba);
            }
        }
#endif
        for (; i < count; i++)""")
    p.write_text(s)


    # Preserve event masks and script calls. A fresh stack argument per call
    # replaces the temporary heap array, even if the script nests a draw.
    p = render / "RenderCanvas.cpp"
    s = p.read_text()
    for event, targets in (
        ("PreRender", ("engine->console", "engine->viewport->Actor()")),
        ("RenderOverlays", ("player->ViewTarget() ? player->ViewTarget() : player", "engine->viewport->Actor()")),
        ("PostRender", ("engine->viewport->Actor()", "engine->console")),
    ):
        for target in targets:
            call = f"{target}, EventName::{event}"
            s = once(s, "CallEvent("+call+", { ExpressionValue::ObjectValue(engine->canvas) });",
                     "do { auto arg50=ExpressionValue::ObjectValue(engine->canvas); VitaCallEvent("+call+", &arg50, 1); } while (false);")
    p.write_text(s)
    edit(e / "Engine.cpp", "CallEvent(console, EventName::Tick, { ExpressionValue::FloatValue(stepElapsed) });",
         "auto delta50=ExpressionValue::FloatValue(stepElapsed); VitaCallEvent(console, EventName::Tick, &delta50, 1);")

    # Split the local player's sampled hot path without changing AI cadence.
    p = e / "Packages/Engine/Actors/Pawn/UPlayerPawn.cpp"
    s = once(p.read_text(), '#include "UPlayerPawn.h"', '#include "UPlayerPawn.h"\n#include "NerfFrameMetrics.h"')
    for code, metric in (("UPawn::Tick(elapsed);","pawnBase"),
                         ("VitaCallEvent(this, EventName::PlayerInput, &vitaArg, 1);","playerInput"),
                         ("VitaCallEvent(this, EventName::PlayerTick, &vitaArg2, 1);","playerScript")):
        s = once(s, code, "{ NerfFrameMetrics::Scope probe50(NerfFrameMetrics::"+metric+"); "+code+" }")
    p.write_text(s)
    p = v / "NerfFrameMetrics.h"
    s = once(p.read_text(), "inline void ReportRender()", """inline uint64_t pawnBase=0, playerInput=0, playerScript=0, groundReuses=0;
inline void ReportRender()""")
    p.write_text(once(s, 'NerfSessionLog::Write("SLOW_COST",line);', '''NerfSessionLog::Write("SLOW_COST",line);
    std::snprintf(line,sizeof(line),"frame=%llu n=120 pawn_us=%llu player_input_us=%llu player_script_us=%llu ground_reuses=%llu",
        U(frame),U(pawnBase),U(playerInput),U(playerScript),U(groundReuses));
    NerfSessionLog::Write("PLAYER_COST",line);
    pawnBase=playerInput=playerScript=groundReuses=0;'''))


    # TryStepToGround used to trace the same displacement twice. Decide
    # before relinking the actor, then let the normal move handle all contacts.
    actors = e / "Packages/Engine/Actors"
    declaration = "CollisionHit TryMove(const vec3& delta, bool dryRun = false, bool isOwnBaseBlocking = true);"
    edit(actors / "UActor.h", declaration, declaration +
         "\n\tCollisionHit TryMoveChecked(const vec3& delta, bool dryRun, bool isOwnBaseBlocking, bool* groundAccepted);")
    p = actors / "UActor_Phys.cpp"
    s = once(p.read_text(), '#include "UActor.h"', '#include "UActor.h"\n#include "NerfFrameMetrics.h"')
    s = once(s, "CollisionHit floorHit = TryMove(stepDownDelta, true);", """static const bool single=VitaConfigInt("ground_single_trace",1)!=0;
    if (single && !bStatic() && bMovable() && !Brush())
    {
        bool accepted=false;
        const auto hit=TryMoveChecked(stepDownDelta,false,true,&accepted);
        if (!accepted) return false;
        if (hit.Fraction != 1.0f) SetBase(hit.Actor,true);
        return true;
    }
    CollisionHit floorHit = TryMove(stepDownDelta, true);""")
    signature = "CollisionHit UActor::TryMove(const vec3& delta, bool dryRun, bool isOwnBaseBlocking)"
    s = once(s, signature, signature + """
{
    return TryMoveChecked(delta, dryRun, isOwnBaseBlocking, nullptr);
}

CollisionHit UActor::TryMoveChecked(const vec3& delta, bool dryRun, bool isOwnBaseBlocking, bool* groundAccepted)""")
    s = once(s, "if (dryRun)\n\t\treturn blockingHit;", """if (groundAccepted)
    {
        if (blockingHit.Fraction == 1.0f || blockingHit.Normal.z < 0.7071f)
            return blockingHit;
        *groundAccepted=true;
        ++NerfFrameMetrics::groundReuses;
    }
    if (dryRun)
        return blockingHit;""")
    p.write_text(s)

    # Check after script/state execution. A queued touch may switch physics
    # back on, and KnowWonder's two tick orders have their own special cases.
    edit(actors / "UActor.cpp", "if (!timerFirst)\n\t\tNerfTick50::Measure",
         """if (!timerFirst && (engine->LaunchInfo.IsKnowWonder() || Physics()!=PHYS_None ||
        (engine->LaunchInfo.ue1Version>=400 && PendingTouch())))
        NerfTick50::Measure""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
