"""B65: controlled PC v300 game-UDP bring-up; no claim of playable online."""
from pathlib import Path
import sys,shutil
from cortex_a9 import once,edit

def main(root):
    v=root/"vita"
    for name in ("b65_wire.h","b65_net.h"):
        shutil.copyfile(Path(__file__).with_name(name),v/name)
    p=root/"src/engine/SurrealEngine/Engine.cpp"
    s=p.read_text()
    s=once(s,'#include "Engine.h"','#include "Engine.h"\n#include "b65_net.h"')
    s=once(s,'Engine::~Engine()\n{','Engine::~Engine()\n{\n    NerfNet65::probe.stop();')
    s=once(s,'NerfSessionLog::Write("PC61","join requested; UE1 gameplay replication unavailable",true);\n        LogMessage("PC multiplayer connection is not implemented in this build.");',
        'NerfSessionLog::Write("NET65","original menu requested a PC game connection",true);\n        NerfNet65::probe.start(url.Host,url.Port);\n        LogMessage("Experimental PC network probe; see NET65 log. Online gameplay is not implemented yet.");')
    s=once(s,'original UBrowser PC masters configured; gameplay replication unavailable','original UBrowser PC masters configured; NET65 lab transport available; gameplay replication unavailable')
    p.write_text(s)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name;s=p.read_text()
        if "B64" not in s:raise RuntimeError(name)
        p.write_text(s.replace("B64-LightLogs","B65-NetLab").replace("B64","B65"))
    edit(v/"CMakeLists.txt",'"00.64"','"00.65"')
    edit(v/"vita_main.cpp","NerfOldLog(item.d_name,64)","NerfOldLog(item.d_name,65)")
    edit(v/"vita_main.cpp","PC browser text TCP/UDP only; no peer or gameplay transport","PC browser and controlled v300 UDP lab; no gameplay replication")
    print("B65: original menu, controlled LAN UDP transport, bounded capture; no P2P, no fake online.")
if __name__=="__main__":main(Path(sys.argv[1]))
