"""B39 main-loop timing, diagnostics and versioned Vita profile."""
from pathlib import Path
import shutil
import sys

from cortex_a9 import edit, once


def frame_metrics(engine, vita):
    shutil.copyfile(Path(__file__).with_name("frame_window.h"), vita / "NerfFrameWindow.h")
    main = engine / "Engine.cpp"
    edit(main, 'uint64_t nerfPaceNow=NerfFrameMetrics::Now();',
         '''const uint64_t nerfBeforePace=NerfFrameMetrics::Now();
        uint64_t nerfPaceNow=nerfBeforePace;''')
    edit(main, 'NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs);',
         'NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs,nerfPaceNow,nerfPaceNow-nerfBeforePace);')

    metrics = vita / "NerfFrameMetrics.h"
    edit(metrics, "#include <cstdint>", '#include <cstdint>\n#include "NerfFrameWindow.h"')
    edit(metrics, "inline void Begin(uint64_t bytes,uint64_t micros) {",
         "inline void Begin(uint64_t bytes,uint64_t micros,uint64_t now,uint64_t pace) {")
    edit(metrics, "    const auto now=Now();", '''    static const bool measure=VitaConfigInt("lab_metrics",1)!=0;
    if (measure && start && now >= start) {
        static NerfFrameWindow window;
        if (window.Add(now-start, {tick,draw,audio,nav,glWait,pace})) {
            char line[512];
            window.Finish(frame,line);
            NerfSessionLog::Write("FRAME_BUDGET",line);
        }
    }''')
    # Nested calls count toward the outer navigation span and need no clock.
    edit(metrics, "Nav():begin(Now()),outer(navDepth++==0){}",
         "Nav():begin(navDepth==0 ? Now() : 0),outer(navDepth++==0){}")

    device = vita / "VitaRenderDevice.cpp"
    edit(device, 'LogMessage("B19 jobs: main_us="+std::to_string(VitaJobs::workUs[0].exchange(0))+',
         '''NerfSessionLog::Write("WORKERS","signals="+std::to_string(VitaJobs::wakeSignals)+
                " coalesced="+std::to_string(VitaJobs::wakesSaved)+
                " parks="+std::to_string(VitaJobs::parked)+
                " park_us="+std::to_string(VitaJobs::parkUs)+
                " timed="+std::to_string(VitaJobs::timeJobs));
            VitaJobs::wakeSignals=VitaJobs::wakesSaved=VitaJobs::parked=VitaJobs::parkUs=0;
            if (VitaJobs::timeJobs)
                LogMessage("B19 jobs: main_us="+std::to_string(VitaJobs::workUs[0].exchange(0))+''')


def trim_diagnostics(engine, vita):
    # The disabled profiler still read the kernel clock, mutated a map for
    # every procedural texture update, and benchmarked the clock every 120 frames.
    texture = engine / "Packages/Engine/Resources/Textures/UTexture.cpp"
    for var in ("vitaStart", "vitaTexStart"):
        edit(texture, f"const double {var} = VitaTimers::Now();",
             f"const double {var} = VitaTimers::enabled ? VitaTimers::Now() : 0.0;")
    text = texture.read_text()
    start = text.index("\t\t\t\tVitaTimers::TexTime& w =")
    end = text.index("\n\t\t\t}", start)
    body = text[start:end]
    text = once(text, body, "\t\t\t\tif (VitaTimers::enabled)\n\t\t\t\t{\n" +
                "\n".join("\t" + s for s in body.splitlines()) + "\n\t\t\t\t}")
    text = once(text, "if (took)", "if (took && VitaTimers::enabled)")
    texture.write_text(once(text, "if (!updates)", "if (!VitaTimers::enabled || !updates)"))

    device = vita / "VitaRenderDevice.cpp"
    text = device.read_text()
    start = text.index('\t\t\tLogMessage("VitaRenderDevice: engine parts,')
    end = text.index('\n\t\t\t{\n\t\t\t\tchar text[200];', start)
    block = text[start:end]
    text = once(text, block, "\t\t\tif (VitaTimers::enabled)\n\t\t\t{\n" +
                "\n".join("\t" + s for s in block.splitlines()) + "\n\t\t\t}")
    text = once(text, "double clockUs = 0.0;\n\t\t\t{",
                "double clockUs = -1.0;\n\t\t\tif (VitaTimers::enabled)\n\t\t\t{")
    device.write_text(text)

    # Keep the on-card stream complete. Bound the duplicate RAM history
    # used for the error window and the secondary last-run text export.
    logger = engine / "Utils/Logger.cpp"
    text = logger.read_text()
    anchor = "Log.push_back(std::move(line));"
    if text.count(anchor) != 2:
        raise RuntimeError("Unexpected logger format")
    logger.write_text(text.replace(anchor, anchor +
        "\n\t\t\tif (printLogDebugger && Log.size() > 2048) Log.pop_front();"))


def apply(root):
    engine = root / "src/engine/SurrealEngine"
    vita = root / "vita"
    frame_metrics(engine, vita)
    trim_diagnostics(engine, vita)
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        path = vita / name
        text = path.read_text()
        if "B38" not in text:
            raise RuntimeError(f"Missing B38 identity in {name}")
        path.write_text(text.replace("B38-CortexA9", "B39-FrameBudget").replace("B38", "B39"))
    edit(vita / "CMakeLists.txt", '"00.38"', '"00.39"')
    edit(vita / "render.cfg", "job_timing=1", "job_timing=0")
    with (vita / "render.cfg").open("a") as cfg:
        cfg.write("job_coalesce=1\njob_sleep=1\n")
    print("B39: worker wake coalescing, bounded spin, frame budget and low-overhead diagnostics.")


if __name__ == "__main__":
    apply(Path(sys.argv[1]).resolve())
