"""B55: bound repeated blocked bot movement within one walking substep."""
from pathlib import Path
import sys
from cortex_a9 import edit, once

def main(root):
    v = root / "vita"
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B54" not in s:
            raise RuntimeError(name)
        p.write_text(s.replace("B54-Pose", "B55-Walk").replace("B54", "B55"))
    edit(v/"vita_main.cpp", "NerfObsolete(item.d_name,54)", "NerfObsolete(item.d_name,55)")
    edit(v/"CMakeLists.txt", '"00.54"', '"00.55"')
    edit(v/"render.cfg", "walk_retry_guard=0", "walk_retry_guard=1")
    p = root/"src/engine/SurrealEngine/Packages/Engine/Actors/UActor_PhysWalking.cpp"
    s = once(p.read_text(), 'VitaConfigInt("walk_retry_guard",0)', 'VitaConfigInt("walk_retry_guard",1)')
    s = once(s, 'NerfSweep52::Retry<BspNode> retry;', 'NerfSweep52::Retry<UActor> retry;')
    s = once(s, 'const vec3 start=Location();', '''++NerfFrameMetrics::walkAttempts;
            const vec3 start=Location();''')
    # The old guard required every intermediate slide to hit the level at
    # fraction zero. Compare completed attempts instead, after all callbacks.
    s = once(s, 'BspNode* wall=guard && hit.Fraction==0 && hit.Actor==Level() ? hit.Node : nullptr;',
             '''UActor* wall=guard && hit.Fraction==0 && hit.Actor &&
                (hit.Actor==Level() || UObject::TryCast<UPawn>(hit.Actor)) ? hit.Actor : nullptr;
            const vec3 obstacle=wall ? wall->Location() : vec3(0.f);''')
    check = 'if(hit.Actor!=Level() || hit.Fraction!=0) wall=nullptr;'
    if s.count(check)!=2:
        raise RuntimeError("unexpected walk slide checks")
    s = s.replace(check, 'if(hit.Actor && hit.Actor!=wall) wall=nullptr;')
    s = once(s, 'if (guard && retry.stop(wall,wall && timeLeft==remaining && Location()==start &&',
             '''if (timeLeft==remaining && Location()==start) ++NerfFrameMetrics::walkStalls;
            if (guard && retry.stop(wall,wall && timeLeft==remaining && Location()==start &&
                !wall->bDeleteMe() && wall->Location()==obstacle &&''')
    p.write_text(s)
    p = v/"NerfFrameMetrics.h"
    edit(p, 'walkRetries=0,warmHits=0;', 'walkRetries=0,warmHits=0,walkAttempts=0,walkStalls=0;')
    edit(p, 'walk_retries_saved=%u warm_hits=%u"', 'walk_retries_saved=%u warm_hits=%u walk_attempts=%u walk_stalls=%u"')
    edit(p, 'culledCylinders,walkRetries,warmHits);', 'culledCylinders,walkRetries,warmHits,walkAttempts,walkStalls);')
    edit(p, 'walkRetries=warmHits=0;', 'walkRetries=warmHits=walkAttempts=walkStalls=0;')

if __name__ == "__main__":
    main(Path(sys.argv[1]))
