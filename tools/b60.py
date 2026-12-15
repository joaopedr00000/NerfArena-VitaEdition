"""B60: opt-in two-peer direct UDP presence experiment, B59 gameplay unchanged."""
from pathlib import Path
import sys, shutil
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    for name in ("peer60_wire.h","peer60_actor.h","peer60_runtime.h"):
        shutil.copyfile(Path(__file__).with_name(name),v/name)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B59" not in s:raise RuntimeError(name)
        p.write_text(s.replace("B59-Gameplay","B60-Peer").replace("B59","B60"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,59)","NerfObsolete(item.d_name,60)")
    edit(v/"CMakeLists.txt",'"00.59"','"00.60"')
    edit(v/"vita_main.cpp","no network transport enabled","direct UDP presence opt-in via peer.cfg; no UE1 replication")
    p=v/"flipendo-vita.cmake"
    edit(p,"-ltaihen_stub","-ltaihen_stub -lSceNet_stub -lSceSysmodule_stub -lSceLibKernel_stub")
    p=e/"Engine.cpp"
    s=once(p.read_text(),'#include "Engine.h"','#include "Engine.h"\n#include "peer60_runtime.h"')
    s=once(s,'UFunction* funcPlayerCalcView =','NerfPeer60::tick(this);\n        UFunction* funcPlayerCalcView =')
    s=once(s,"void Engine::UnloadMap()\n{","void Engine::UnloadMap()\n{\n    NerfPeer60::forget();")
    s=once(s,"Engine::~Engine()\n{","Engine::~Engine()\n{\n    NerfPeer60::forget();\n    NerfPeer60::runtime.close();")
    p.write_text(s)
    p=e/"Packages/Engine/Resources/Level/ULevel.cpp"
    s=once(p.read_text(),'#include "ULevel.h"','#include "ULevel.h"\n#include "peer60_actor.h"')
    s=once(s,"void ULevel::TickActor(float elapsed, UActor* actor)\n{","void ULevel::TickActor(float elapsed, UActor* actor)\n{\n    if(actor && actor==NerfPeer60::ghost)return;")
    p.write_text(s)
    print("B60: opt-in authenticated UDP two-peer presence, same-map visual proxy; no combat replication.")
if __name__=="__main__":main(Path(sys.argv[1]))
