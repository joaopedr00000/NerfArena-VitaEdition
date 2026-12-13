"""B43: reduce BSP span work and tune static navigation cache associativity."""
from pathlib import Path
import sys
import shutil
from cortex_a9 import once

def main(root):
    vita=root/"vita"
    engine=root/"src/engine/SurrealEngine"
    shutil.copyfile(Path(__file__).with_name("mesh_work_stats.h"),vita/"mesh_work_stats.h")
    clip=vita/"VitaClipBits.h"
    s=once(clip.read_text(),"    bool AnyOpen(int top, int bottom, int x0, int x1) const",
           """    bool RowClosed(int y) const {
        return fastRows && words<=32 && rowOpen[y]==0;
    }

    bool AnyOpen(int top, int bottom, int x0, int x1) const""")
    clip.write_text(s)
    p=vita/"VitaClipperPolygon.h"
    s=p.read_text()
    s=once(s,"if (lineMin[y] > lineMax[y])",
        "if ((VitaUseBits && VitaBits.RowClosed(y)) || lineMin[y] > lineMax[y])")
    # Preserve the cheap original all-inside early scan. On crossing
    # polygons, carry each edge's end distance forward to the next edge.
    s=once(s,"""\t\tint m = 0;
\t\tfor (int i = 0; i < n && m + 2 <= MaxVertices; i++)""","""        int m = 0;
        const float firstDistance=distance(input[0],plane);
        float previousDistance=firstDistance;
        for (int i = 0; i < n && m + 2 <= MaxVertices; i++)""")
    s=once(s,"const float da = distance(a, plane);\n\t\t\tconst float db = distance(b, plane);",
        """const float da = previousDistance;
            const float db = i+1==n ? firstDistance : distance(b,plane);
            previousDistance=db;""")
    p.write_text(s)
    # Four ways preserve exact matches that formerly collided in the direct
    # mapped table. Same scope, same epoch, same key, same dynamic checks.
    p=engine/"Collision/TopLevel/TraceTest.cpp"
    s=p.read_text()
    s=once(s,"entry=&staticCache[hash%staticCache.size()];\n            cacheHit=entry->scan==scopeId && entry->epoch==vitaLevelEpoch && entry->model==world.model && entry->owner==world.owner &&\n                std::memcmp(entry->key,key,sizeof(key))==0;",
        """const size_t ways=4;
            const size_t base=(hash%(staticCache.size()/ways))*ways;
            entry=&staticCache[base+((hash>>16)&3u)];
            for(size_t i=0;i<ways;++i) {
                auto& e=staticCache[base+i];
                if(e.scan==scopeId && e.epoch==vitaLevelEpoch && e.model==world.model && e.owner==world.owner &&
                   std::memcmp(e.key,key,sizeof(key))==0) {
                    entry=&e;cacheHit=true;break;
                }
                if(e.scan!=scopeId) entry=&e;
            }""")
    p.write_text(s)
    device=vita/"VitaRenderDevice.cpp"
    s=once(device.read_text(),'#include "NerfFrameMetrics.h"','#include "NerfFrameMetrics.h"\n#include "mesh_work_stats.h"')
    s=once(s,'NerfSessionLog::Write("WORKERS","signals="+std::to_string(VitaJobs::wakeSignals)+',
        '''NerfSessionLog::Write("MESH_WORK","parallel_batches="+std::to_string(NerfMeshWork::stats.parallelBatches)+
                " parallel_tris="+std::to_string(NerfMeshWork::stats.parallelTris)+
                " parallel_us="+std::to_string(NerfMeshWork::stats.parallelUs)+
                " serial_large_batches="+std::to_string(NerfMeshWork::stats.serialBatches)+
                " serial_large_tris="+std::to_string(NerfMeshWork::stats.serialTris)+
                " serial_large_us="+std::to_string(NerfMeshWork::stats.serialUs)+
                " worker_jobs="+std::to_string(NerfMeshWork::stats.workerJobs));
            NerfMeshWork::stats={};
            NerfSessionLog::Write("WORKERS","signals="+std::to_string(VitaJobs::wakeSignals)+''')
    device.write_text(s)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=vita/name
        s=p.read_text()
        if "B42" not in s: raise RuntimeError("Missing B42 identity in "+name)
        p.write_text(s.replace("B42-Hotpaths","B43-RenderWorkers").replace("B42","B43"))
    p=vita/"CMakeLists.txt"
    p.write_text(once(p.read_text(),'"00.42"','"00.43"'))
    p=vita/"render.cfg"
    s=once(p.read_text(),"nav_world_cache_slots=256","nav_world_cache_slots=1024")
    p.write_text(s+"\nmesh_stream_workers=1\nmesh_stream_worker_min=384\n")
    print("B43: parallel mesh payload fill, exact closed-row skips, clip distance reuse, four-way scoped navigation cache.")

if __name__=="__main__":
    main(Path(sys.argv[1]))
