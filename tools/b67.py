"""Connect the original LAN browser to a private, explicitly diagnostic lobby."""
import shutil,sys
from pathlib import Path
from cortex_a9 import once,edit

def main(root):
    v=root/"vita";e=root/"src/engine/SurrealEngine"
    for name in ("b67_wire.h","b67_net.h"):
        shutil.copyfile(Path(__file__).with_name(name),v/name)
    p=e/"Engine.cpp";s=p.read_text()
    s=once(s,'#include "b66_net.h"','#include "b66_net.h"\n#include "b67_net.h"')
    s=once(s,'NerfP2P66::lab.stop();','NerfLan67::session.stop();\n    NerfP2P66::lab.stop();')
    # This is a lobby, not a local game disguised as netplay. Do not strip
    # Listen and travel: the UE1 GameInfo/actor replication is still absent.
    s=once(s,'''NerfSessionLog::Write("NET65","listen requested; hosting not implemented; local map travel prevented",true);
            LogMessage("Hosting is not implemented in this test build.");
            return;''','''if(NerfLan67::session.hosting()){
                NerfLan67::session.stop();
                LogMessage("LAN lobby hidden.");
            }else{
                NerfLan67::session.startHost();
                LogMessage("Starting private LAN lobby (no gameplay replication).");
            }
            return;''')
    s=once(s,'NerfNet65::probe.start(url.Host,url.Port);','''if(url.Port==NerfLan67::LobbyPort){
            NerfLan67::session.startJoin(url.Host);
            LogMessage("Joining private LAN lobby (not a gameplay connection).");
            return;
        }
        NerfNet65::probe.start(url.Host,url.Port);''')
    # Inform the original player console from the engine thread, not worker.
    anchor="NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs,nerfPaceNow,nerfPaceNow-nerfBeforePace);"
    s=once(s,anchor,anchor+'''
        if(LaunchInfo.IsNerfArenaBlast()){
            static int lastLAN67=0;
            const int state=NerfLan67::session.state();
            if(state!=lastLAN67){
                lastLAN67=state;
                const char* msg=state==1?"LAN visible (lobby only)":state==2?"LAN lobby connected; gameplay not implemented":state==3?"LAN lobby connection failed":"LAN hidden/disconnected";
                LogMessage(msg);
                if(viewport && viewport->Actor() && FindEventFunction(viewport->Actor(),NameString("ClientMessage")))
                    CallEvent(viewport->Actor(),NameString("ClientMessage"),{ExpressionValue::StringValue(msg)});
            }
        }
''')
    # Optional presence only in actual PointBlast gameplay. Default off.
    anchor='if(LevelPackage->GetPackageName().ToString()=="PM-Amateur") {'
    s=once(s,anchor,'''if(LaunchInfo.IsNerfArenaBlast()){
            if(url.Host.empty() && LevelPackage->GetPackageName().ToString().rfind("PM-",0)==0 &&
               GameInfo && GameInfo->IsA("DeathMatchGame") &&
               (VitaConfigInt("lan_visible",0)!=0 || NerfLan67::session.hosting())){
                NerfLan67::session.startHost();
            }else if(NerfLan67::session.hosting()){
                NerfLan67::session.stop();
            }
        }
        '''+anchor)
    # Console shortcuts if available on the device. Keep normal map commands.
    anchor='else if ((command == "open" || command == "start") && args.size() == 2)'
    s=once(s,anchor,'''else if (command == "p2p" && args.size()==2 && LaunchInfo.IsNerfArenaBlast())
    {
        if(args[1]=="host")NerfLan67::session.startHost();
        else if(args[1]=="hide")NerfLan67::session.stop();
        return {};
    }
    '''+anchor)
    p.write_text(s)
    # Redirect only legacy LAN browser beacons; Internet browser remains
    # unchanged. The host never registers with an external master.
    p=e/"Packages/IpDrv/UUdpLink.cpp";s=p.read_text()
    s=once(s,'#include "pc61_net.h"','#include "pc61_net.h"\n#include "b67_net.h"')
    s=once(s,'auto a=address(addr.Addr,sceNetHtons(uint16_t(addr.Port)));std::string msg=s;', '''auto a=address(addr.Addr,sceNetHtons(uint16_t(addr.Port)));
 if(IsA("UBrowserLocalLink")&&s=="REPORTQUERY"){
    if(!NerfLan67::broadcastTarget(handle,a))return false;
    if(HasProperty("BeaconProduct"))SetString("BeaconProduct","nerfarena");
 }
 std::string msg=s;''')
    s=once(s,'addr.Addr=a.sin_addr.s_addr;addr.Port=sceNetNtohs(a.sin_port);','''if(IsA("UBrowserLocalLink")){
    NerfLan67::Subnet local;
    if(!NerfLan67::localSubnet(local)||!local.allows(sceNetNtohl(a.sin_addr.s_addr)))return 0;
 }
 addr.Addr=a.sin_addr.s_addr;addr.Port=sceNetNtohs(a.sin_port);''')
    p.write_text(s)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name;s=p.read_text()
        if "B66" not in s:raise RuntimeError(name)
        p.write_text(s.replace("B66-P2PLab","B67-LANLobby").replace("B66","B67"))
    edit(v/"CMakeLists.txt",'"00.66"','"00.67"')
    edit(v/"vita_main.cpp","NerfOldLog(item.d_name,66)","NerfOldLog(item.d_name,67)")
    edit(v/"flipendo-vita.cmake","-lSceNet_stub","-lSceNet_stub -lSceNetCtl_stub")
    with (v/"render.cfg").open("a") as f:f.write("\nlan_visible=0\n")
    print("B67: private subnet LAN browser and lobby join; explicit visibility, no gameplay replication")
if __name__=="__main__":main(Path(sys.argv[1]))
