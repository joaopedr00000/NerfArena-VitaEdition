"""B64: log-only retention and lighter diagnostic cadence; preserve gameplay."""
from pathlib import Path
import sys
from cortex_a9 import once,edit

def main(root):
    v=root/"vita"
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name;s=p.read_text()
        if "B63" not in s:raise RuntimeError(name)
        p.write_text(s.replace("B63-CPU","B64-LightLogs").replace("B63","B64"))
    edit(v/"CMakeLists.txt",'"00.63"','"00.64"')
    # Use the already validated allowlist and nonrecursive, startup-only
    # enumeration. Old profiles are no longer deletion candidates.
    edit(v/"vita_main.cpp",'VitaConfigInt("cleanup_old_versions",0)','VitaConfigInt("cleanup_old_logs",1)')
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,63)","NerfOldLog(item.d_name,64)")
    p=v/"render.cfg"
    s=once(p.read_text(),"cleanup_old_versions=0","cleanup_old_logs=1")
    s=once(s,"tick_sample_every=120","tick_sample_every=600")
    p.write_text(s)
    # Keep independent 120-frame FRAME_BUDGET and RENDER_COST totals
    # and all immediate error/spike messages. Reduce only legacy renderer
    # summaries and expensive sampled actor timings. Renderer averages
    # use accFrames, and the legacy percentile uses the actual new window.
    p=v/"VitaRenderDevice.cpp"
    s=p.read_text()
    s=once(s,"if (++accFrames == 120)","if (++accFrames == 600)")
    s=once(s,"static double samples[120];","static double samples[600];")
    s=once(s,"if(n==120) {","if(n==600) {")
    s=once(s,'+" n=120 p99_ms="+std::to_string(samples[118])+','+" n=600 p99_ms="+std::to_string(samples[593])+')
    s=once(s,'+" max_ms="+std::to_string(samples[119])+','+" max_ms="+std::to_string(samples[599])+')
    p.write_text(s)
    print("B64: log-only startup retention; legacy summaries and sampled actor timings every 600 frames; core 120-frame metrics retained.")
if __name__=="__main__":main(Path(sys.argv[1]))
