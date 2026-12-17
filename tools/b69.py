"""B69: contain actor lifetime faults identified in the B68 hardware dump."""
from pathlib import Path
import sys
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    # A native pointer can outlive the script references considered by
    # RefCleaner/VitaFindUnreached. Keep the original lightweight actor
    # shells and their shared bDeleteMe blocks. Large model/level arrays
    # are still released by HollowModel/HollowLevel.
    p=v/"VitaLevelRelease.h"
    s=once(p.read_text(),'if (VitaConfigInt("level_free_actors", 1) && !hollowed.empty())',
        'if (VitaConfigInt("level_free_actors", 0) && !hollowed.empty())')
    s=once(s,"size_t freed = 0;","size_t freed = 0;\n        LogMessage(\"B69 lifetime: retaining actor shells by default; hollowed=\" + std::to_string(hollowed.size()));")
    p.write_text(s)

    # Destroy must never null a different actor if the cached Index is
    # stale. Only fall back to a scan on a genuine mismatch.
    p=e/"Packages/Engine/Actors/UActor.cpp"
    s=p.read_text()
    if 'level->Actors[Index] = nullptr;' not in s:
        raise RuntimeError("B69: actor removal anchor changed")
    s=once(s,'if (Index == -1)\n\t\tthrow std::runtime_error("Actor index was never set!");\n\tlevel->Actors[Index] = nullptr;',
        r'''if(Index>=0 && static_cast<size_t>(Index)<level->Actors.size() && level->Actors[Index]==this){
        level->Actors[Index]=nullptr;
    }else{
        size_t removed69=0;
        for(auto& slot:level->Actors)if(slot==this){slot=nullptr;++removed69;}
        NerfSessionLog::Write("ACTOR_LIFETIME","destroy_index_mismatch index="+std::to_string(Index)+
            " removed="+std::to_string(removed69),true);
    }''')
    p.write_text(s)

    # Verify the new level once, against actual GC allocations, before
    # touching properties or vtables of its actor slots. No per-frame hash
    # table in the normal gameplay hot path.
    p=e/"Packages/Engine/Resources/Level/ULevel.cpp"
    s=once(p.read_text(),'#include "Precomp.h"','#include "Precomp.h"\n#include "VitaLevelEpoch.h"\n#include "NerfSessionLog.h"\n#include <unordered_set>')
    s=once(s,"void ULevel::Tick(float elapsed, bool gamePaused)\n{",
        r'''void ULevel::Tick(float elapsed, bool gamePaused)
{
    if(this==engine->Level){
        static ULevel* checked69=nullptr;
        static int epoch69=-1;
        if(checked69!=this || epoch69!=vitaLevelEpoch){
            checked69=this;epoch69=vitaLevelEpoch;
            std::unordered_set<GCObject*> live69;
            for(GCObject* obj:GC::GetObjects())live69.insert(obj);
            unsigned invalid69=0,index69=0;
            for(size_t i=0;i<Actors.size();++i){
                UActor*& a=Actors[i];
                if(!a)continue;
                auto* obj=static_cast<GCObject*>(a);
                if(!live69.count(obj) || dynamic_cast<UActor*>(obj)!=a || !a->PropertyData.Data){
                    ++invalid69;
                    NerfSessionLog::Write("ACTOR_LIFETIME","invalid_slot="+std::to_string(i)+
                        " address="+std::to_string(reinterpret_cast<uintptr_t>(a)),true);
                    a=nullptr;continue;
                }
                if(a->Index!=static_cast<int>(i)){a->Index=static_cast<int>(i);++index69;}
            }
            if(invalid69 || index69)++vitaActorsVersion;
            NerfSessionLog::Write("ACTOR_LIFETIME","epoch="+std::to_string(epoch69)+
                " slots="+std::to_string(Actors.size())+" invalid="+std::to_string(invalid69)+
                " index_repaired="+std::to_string(index69),true);
        }
    }''')
    p.write_text(s)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        p.write_text(p.read_text().replace("B68-HudAudit","B69-ActorLifetime").replace("B68","B69"))
    edit(v/"CMakeLists.txt",'"00.68"','"00.69"')
    edit(v/"vita_main.cpp","NerfOldLog(item.d_name,68)","NerfOldLog(item.d_name,69)")
    p=v/"render.cfg"
    s=p.read_text()
    if "level_free_actors=" in s:
        import re
        s=re.sub(r"(?m)^level_free_actors=.*$","level_free_actors=0",s)
    else:s+="\nlevel_free_actors=0\n"
    p.write_text(s)
    print("B69: retain hollow actor shells, validate active level slots, guard Destroy indices; HUD metrics retained.")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
