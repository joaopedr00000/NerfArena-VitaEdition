"""B54: reuse immutable indexed mesh frame pairs on the engine thread."""
from pathlib import Path
import sys
from cortex_a9 import edit

def main(root):
    v = root / "vita"
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B53" not in s:
            raise RuntimeError(name)
        p.write_text(s.replace("B53-Indexed", "B54-Pose").replace("B53", "B54"))
    edit(v/"vita_main.cpp", "NerfObsolete(item.d_name,53)", "NerfObsolete(item.d_name,54)")
    edit(v/"CMakeLists.txt", '"00.53"', '"00.54"')
    edit(v/"render.cfg", "gpu_indexed=1", "gpu_indexed=1\nmesh_pose_cache=1")
    edit(v/"VitaRenderDevice.cpp", "std::to_string(NerfMeshWork::stats.verticesSaved));",
         """std::to_string(NerfMeshWork::stats.verticesSaved)+
                " pose_hits="+std::to_string(NerfMeshWork::stats.poseHits)+
                " pose_misses="+std::to_string(NerfMeshWork::stats.poseMisses)+
                " pose_vertices="+std::to_string(NerfMeshWork::stats.poseVertices));""")

if __name__ == "__main__":
    main(Path(sys.argv[1]))
