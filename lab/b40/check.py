"""Linux integration fixtures for the pinned, prepared Vita sources."""
import os
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
root = here.parents[1]
app = root / "work" / "flipendo"
engine = app / "src" / "engine" / "SurrealEngine"
vita = app / "vita"
out = root / "work" / "b40-check"
sys.path.insert(0, str(root / "lab"))
from frame_budget import analyze


def extract(path, target, begin, end):
    src = path.read_text()
    start = src.index(begin)
    stop = src.index(end, start)
    (out / target).write_text(src[start:stop])


def compile_test(name, *flags):
    exe = out / Path(name).name
    subprocess.run([
        "g++", "-std=c++20", "-O1", "-g", "-pthread", "-fno-omit-frame-pointer", "-no-pie",
        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
        "-I", root / "tools" / "host", "-I", out, "-I", vita, *flags,
        here / (name + ".cpp"), "-o", exe
    ], check=True)
    return exe


def main():
    out.mkdir(exist_ok=True)
    # Stubs replace only platform services, the engine's actor model and
    # the clock. No copy of the algorithms under test lives in the lab.
    extract(engine / "Utils/File.cpp", "HostIO.h",
            "class FileImpl : public File\n{\npublic:\n\tstatic inline uint64_t statBytes",
            "// vita-bootcounters")
    io = compile_test("io", "-Wno-deprecated-declarations")
    for gate in ("0", "1"):
        subprocess.run([io, gate], check=True, cwd=out, timeout=30)

    sweeps = compile_test("sweeps", "-I", engine,
                          engine / "Collision/BottomLevel/TraceAABBModel.cpp")
    subprocess.run([sweeps], check=True, cwd=out, timeout=60)

    subprocess.run([compile_test("sweep52", "-I", engine)], cwd=out, check=True, timeout=30)

    records = []
    for kernel in (root / "work/b43-sweep.cpp", engine / "Collision/BottomLevel/TraceAABBModel.cpp"):
        exe = compile_test("compare_sweep", "-I", engine, "-I", engine / "Collision/BottomLevel", kernel)
        records.append(subprocess.check_output([exe], cwd=out, timeout=60))
    assert records[0] == records[1]
    print("12000 exact B43/B52 sweep transcripts matched")

    extract(engine / "Packages/Engine/Actors/Pawn/UPawn_Path.cpp", "HostRoutes.h",
            "namespace {\nstruct NerfInventoryRoutes", "UObject* UPawn::FindBestInventoryPath")
    stage = (vita / "NerfRouteStage.h").read_text()
    (out / "HostRouteStage.h").write_text(stage.replace('#include "NerfFrameMetrics.h"', ""))
    routes = compile_test("routes", "-D__vita__")
    env = {k: v for k, v in os.environ.items() if not k.startswith("RCFG_")}
    subprocess.run([routes], check=True, cwd=out, timeout=60, env=env)

    extract(vita / "VitaRenderDevice.cpp", "HostTile.h",
            "const size_t first=batchVerts.size();\n    batchVerts.resize(first+6);", "\n}")
    subprocess.run([compile_test("tiles")], cwd=out, check=True, timeout=30)

    actors = engine / "Packages/Engine/Actors"
    physics = actors / "UActor_Phys.cpp"
    extract(physics, "HostGround.h", "bool UActor::TryStepToGround(",
            "void UActor::RecomputeVelocityFromDisplacement(")
    extract(physics, "HostFloorGate.h", "if (groundAccepted)", "vec3 actuallyMoved = delta")
    ground = compile_test("ground51")
    for gate in ("0", "1"):
        subprocess.run([ground], cwd=out, check=True, timeout=30, env=dict(env, GROUND_TEST=gate))
    extract(actors / "UActor.cpp", "HostIdleGate.h", "if (!timerFirst &&", "NerfTick50::Measure")
    extract(physics, "HostTick49.h",
            "for (float timeLeft = elapsed;", "\n}")
    extract(engine / "Packages/Engine/Resources/Mesh/UMesh.h", "HostSeq49.h",
            "MeshAnimSeq* GetSequence(", "Array<vec3> Verts;")
    subprocess.run([compile_test("tick49")], cwd=out, check=True, timeout=30)

    # Compare the pinned and the patched polygon rasterizers on identical input.
    original = subprocess.check_output(["git", "show", "HEAD:VitaClipperPolygon.h"],
                                       cwd=vita, text=True)
    start, end = "bool BspClipper::VitaCheckPolygon(", "// vis_threads"
    original = original[original.index(start):original.index(end, original.index(start))]
    (out / "OldPolygon.h").write_text(original.replace(start, "bool BspClipper::Original("))
    extract(vita / "VitaClipperPolygon.h", "NewPolygon.h", start, end)
    subprocess.run([compile_test("clip")], cwd=out, check=True, timeout=60)
    subprocess.run([compile_test("../../tools/test_mesh_stream")], cwd=out, check=True, timeout=60)
    subprocess.run([compile_test("../../tools/test_scene")], cwd=out, check=True, timeout=60)
    subprocess.run([compile_test("../../tools/test_stability")], cwd=out, check=True, timeout=60)

    lights = engine / "Light/LightSystem_Light.cpp"
    extract(lights, "HostWarm.h", "void LightSystem::WarmMaps52()", "TextureInfo LightSystem::GetLevelLightmap(")
    extract(lights, "HostWarmDraw.h", "if(!dynamicMover && model==engine->Level->Model && !warmed52.empty()",
            "if (dynamicMover)")
    subprocess.run([compile_test("warm52")], cwd=out, check=True, timeout=30)
    shadow = (engine / "Light/Shadowmap.cpp").read_text()
    (out / "HostShadow.h").write_text(shadow[shadow.index("Shadowmap::Shadowmap()"):])
    extract(engine / "Native/NObject.cpp", "HostHUD.h", "static bool NerfHudName(",
            "void NObject::Enable(")
    for case in ("shadow", "hud"):
        subprocess.run([compile_test(case, "-I", engine)], cwd=out, check=True, timeout=60)

    metrics = (vita / "NerfFrameMetrics.h").read_text()
    for header in ("VitaConfig.h", "NerfSessionLog.h"):
        metrics = metrics.replace(f'#include "{header}"', "")
    (out / "HostMetrics.h").write_text(metrics)
    log = subprocess.check_output([compile_test("metrics")], cwd=out, text=True, timeout=30)
    spikes = [line for line in log.splitlines() if "[RENDER_SPIKE]" in line]
    assert len(spikes) == 2
    assert all(line.endswith("visibility_us=1200 opaque_us=2300 actors_us=1700 "
                             "canvas_actor_us=800 light_rebuild_us=1250") for line in spikes)
    report = analyze(log, fps=60)
    cost = report["render_cost"]
    assert cost["complete"] and cost["frames"] == 1800
    assert cost["mean_ms_per_frame"]["hud"] == 3
    assert cost["detail_ms_per_frame"] == dict(pre=0.5, overlays=1.2, post=1.3, canvas_actor=0.8)
    for key, count in dict(cpu_groups=8, cpu_tris=62, name_hits=12, texels_skipped=2048).items():
        assert cost["totals"][key] == count * 1800
    assert cost["mean_ms_per_frame"]["visibility"] == 1.2
    assert cost["totals"]["hud_whole_skipped"] == 1
    assert cost["totals"]["stream_tris"] == 1800 * 1827
    assert report["over_16_667ms"] == 1800 and cost["totals"]["work_over_16667"] == 450
    assert not report["passes_frame_budget"]
    print("Render timing, warmup and pacing checks passed")


if __name__ == "__main__":
    main()
