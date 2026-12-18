"""Opt-in LAN mesh diagnostics; no gameplay authority or actual bots."""
import shutil
import sys
from pathlib import Path
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    for name in ("b66_mesh.h","b66_net.h"):
        shutil.copyfile(Path(__file__).with_name(name),v/name)
    p=root/"src/engine/SurrealEngine/Engine.cpp"
    s=p.read_text()
    s=once(s,'#include "b65_net.h"','#include "b65_net.h"\n#include "b66_net.h"')
    s=once(s,'NerfNet65::probe.stop();','NerfP2P66::lab.stop();\n    NerfNet65::probe.stop();')
    anchor='NerfSessionLog::Write("PC61","original UBrowser PC masters configured; NET65 lab transport available; gameplay replication unavailable",true);'
    s=once(s,anchor,anchor+'\n        NerfP2P66::lab.start();')
    p.write_text(s)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B65" not in s:raise RuntimeError(name)
        p.write_text(s.replace("B65-NetLab2","B66-P2PLab").replace("B65","B66"))
    edit(v/"CMakeLists.txt",'"00.65"','"00.66"')
    edit(v/"vita_main.cpp","NerfOldLog(item.d_name,65)","NerfOldLog(item.d_name,66)")
    print("B66: opt-in LAN heartbeats, host candidate and bot owner plan; offline unchanged.")
if __name__=="__main__":main(Path(sys.argv[1]))
