"""B61: restore original UBrowser text transport for PC server discovery only."""
from pathlib import Path
import sys,shutil
from cortex_a9 import once,edit
def main(root):
    v=root/"vita";e=root/"src/engine/SurrealEngine";ip=e/"Packages/IpDrv"
    for name in ("pc61_net.h","pc61_framing.h","pc61_validate.h"):
        shutil.copyfile(Path(__file__).with_name(name),v/name)
    for name in ("UTcpLink","UUdpLink"):
        shutil.copyfile(Path(__file__).with_name(name+"61.cpp"),ip/(name+".cpp"))
    p=ip/"UTcpLink.h"
    edit(p,"socket_t handle = invalid_socket_value;","socket_t handle = invalid_socket_value;\n    int phase61=0;\n    bool opened61=false;\n    uint64_t deadline61=0;\n    std::string rx61,tx61;")
    p=ip/"UInternetLink.cpp"
    s=p.read_text()
    # Retain original VM struct marshalling, but fix captured status race and use native resolver.
    s=once(s,'#include "Engine.h"','#include "Engine.h"\n#include "pc61_net.h"')
    s=once(s,"if (ResolveStatus == 2)","if (resolveStatus == 2)")
    s=once(s,"else if (ResolveStatus == 3)","else if (resolveStatus == 3)")
    start=s.index("void UInternetLink::Resolve(");end=s.index("std::string UInternetLink::IpAddrToString",start)
    s=s[:start]+"""void UInternetLink::Resolve(const std::string& Domain)
{
    std::unique_lock<std::mutex> lock(Mutex);
    if(ResolveStatus==1)return;
    lock.unlock();
    if(Thread.joinable())Thread.join();
    lock.lock();ResolveStatus=1;
    Thread=std::thread([this,Domain](){
        uint32_t addr=0;bool ok=NerfPC61::resolve(Domain,addr);
        std::lock_guard<std::mutex> guard(Mutex);
        ResolvedAddr.Addr=addr;ResolvedAddr.Port=7777;
        ResolveStatus=ok?2:3;
        NerfSessionLog::Write("PC61",std::string("DNS ")+(ok?"ok ":"failed ")+Domain,true);
    });
}
"""+s[end:]
    s=s.replace("std::to_string(ntohs(Arg.Port))","std::to_string(Arg.Port)").replace("Addr.Port = htons(7777);","Addr.Port = 7777;").replace("Addr.Port = htons(std::atoi(Str.substr(portStart + 1).c_str()));","Addr.Port = std::atoi(Str.substr(portStart + 1).c_str());").replace("Addr.Port != 0 && Addr.Port != 0xffff","Addr.Port > 0 && Addr.Port <= 65535")
    p.write_text(s)
    p=e/"Native/NInternetLink.cpp"
    s=once(p.read_text(),'#include "NInternetLink.h"','#include "NInternetLink.h"\n#include "pc61_validate.h"')
    s=once(s,'LogUnimplemented("InternetLink.Validate");\n\tReturnValue = "";','ReturnValue = NerfPC61::validate(ValidationString, GameName);')
    p.write_text(s)
    p=e/"Engine.cpp"
    s=once(p.read_text(),'#include "Engine.h"','#include "Engine.h"\n#include "NerfSessionLog.h"') if '#include "NerfSessionLog.h"' not in p.read_text() else p.read_text()
    s=once(s,'LoadEngineSettings();','''LoadEngineSettings();
    if(LaunchInfo.IsNerfArenaBlast()){
        packages->SetIniValue("System","UBrowserAll","ListFactories","UBrowser.UBrowserGSpyFact,MasterServerAddress=master.oldunreal.com,MasterServerTCPPort=28900,MasterServerTimeout=20,Region=0,GameName=nerfarena,bCompatibleServersOnly=True",0);
        packages->SetIniValue("System","UBrowserAll","ListFactories","UBrowser.UBrowserGSpyFact,MasterServerAddress=master.333networks.com,MasterServerTCPPort=28900,MasterServerTimeout=20,Region=0,GameName=nerfarena,bCompatibleServersOnly=True",1);
        packages->SetIniValue("System","UBrowserAll","bFallbackFactories","False");
        packages->SetIniValue("System","UBrowser.UBrowserMainClientWindow","bKeepMasterServer","True");
        NerfSessionLog::Write("PC61","original UBrowser PC masters configured; gameplay replication unavailable",true);
    }''')
    # Never interpret a remote map as a local map or start a fake offline match.
    s=once(s,"UnrealURL url(newURL);",'''UnrealURL url(newURL);
    if(LaunchInfo.IsNerfArenaBlast()&&!url.Host.empty()){
        NerfSessionLog::Write("PC61","join requested; UE1 gameplay replication unavailable",true);
        LogMessage("PC multiplayer connection is not implemented in this build.");
        return;
    }''')
    p.write_text(s)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name;s=p.read_text()
        if "B59" not in s:raise RuntimeError(name)
        p.write_text(s.replace("B59-Gameplay","B61-PCBrowser").replace("B59","B61"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,59)","NerfObsolete(item.d_name,61)")
    edit(v/"CMakeLists.txt",'"00.59"','"00.61"')
    edit(v/"vita_main.cpp","no network transport enabled","PC browser text TCP/UDP only; no peer or gameplay transport")
    edit(v/"flipendo-vita.cmake","-ltaihen_stub","-ltaihen_stub -lSceNet_stub -lSceSysmodule_stub -lSceLibKernel_stub")
    print("B61: original UBrowser discovery transport, no P2P, no new menu.")
if __name__=="__main__":main(Path(sys.argv[1]))
