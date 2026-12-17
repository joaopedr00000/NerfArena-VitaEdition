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

    # The original UnrealURL parser drops the last option in multi-option
    # URLs and never populates Host. Intercept explicit networking requests
    # before normal local map travel, including the console open path.
    s=p.read_text()
    s=once(s,'UnrealURL url(newURL);','''UnrealURL url(newURL);
    if(LaunchInfo.IsNerfArenaBlast()){
        NerfWire65::Endpoint target;
        if(NerfWire65::endpoint(newURL,target)){
            url.Host=target.host;url.Port=target.port;
        }
        if(NerfWire65::listenOption(newURL)){
            NerfSessionLog::Write("NET65","listen requested; hosting not implemented; local map travel prevented",true);
            LogMessage("Hosting is not implemented in this test build.");
            return;
        }
    }''')
    s=once(s,'else if ((command == "open" || command == "start") && args.size() == 2)\n\t{\n\t\tconst std::string& maparg = args[1];\n\n\t\tUnrealURL url(maparg);','''else if (command == "nerfecho" && args.size() == 2)
    {
        NerfWire65::Endpoint target;
        if(LaunchInfo.IsNerfArenaBlast() && NerfWire65::endpoint(args[1],target)){
            NerfNet65::probe.start(target.host,target.port,true);
            LogMessage("LAN echo started; see NET65 log.");
        } else LogMessage("Usage: nerfecho 192.168.1.10:4444");
        return {};
    }
    else if ((command == "open" || command == "start") && args.size() == 2)
    {
        const std::string& maparg = args[1];
        NerfWire65::Endpoint target;
        if(LaunchInfo.IsNerfArenaBlast() && NerfWire65::endpoint(maparg,target)){
            ClientTravel(maparg,ETravelType::TRAVEL_Absolute,false);
            return {};
        }

        UnrealURL url(maparg);''')
    p.write_text(s)
    # The Vita upstream pass already moves the hot size_t checks to a
    # cold helper. Preserve that optimization and pass the failure context.
    q=root/"src/engine/SurrealEngine/Packages/Core/UObject.h"
    old=q.read_text()
    old=once(old,'inline void PropertyOffsetOutOfBounds() { Exception::Throw("Property offset out of bounds!"); }',
        'inline void PropertyOffsetOutOfBounds(size_t offset, size_t size) { Exception::Throw("Property offset out of bounds! offset="+std::to_string(offset)+" size="+std::to_string(size)); }')
    call='PropertyOffsetOutOfBounds();'
    if old.count(call)!=2:raise RuntimeError("unexpected Vita cold bounds helper calls")
    q.write_text(old.replace(call,'PropertyOffsetOutOfBounds(offset, Size);'))
    # Other overloads retain their existing checks. Do not assume that
    # the pinned platform patches left the upstream literal count intact.
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name;s=p.read_text()
        if "B64" not in s:raise RuntimeError(name)
        p.write_text(s.replace("B64-LightLogs","B65-NetLab2").replace("B64","B65"))
    edit(v/"CMakeLists.txt",'"00.64"','"00.65"')
    edit(v/"vita_main.cpp","NerfOldLog(item.d_name,64)","NerfOldLog(item.d_name,65)")
    edit(v/"vita_main.cpp","PC browser text TCP/UDP only; no peer or gameplay transport","PC browser and controlled v300 UDP lab; no gameplay replication")
    print("B65: original menu, controlled LAN UDP transport, bounded capture; no P2P, no fake online.")
if __name__=="__main__":main(Path(sys.argv[1]))
