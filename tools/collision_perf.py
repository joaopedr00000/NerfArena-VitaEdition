"""Apply B39 collision and reachability changes to the pinned Vita port."""
from pathlib import Path
import shutil
import sys

from cortex_a9 import once


def incoming_index(vita):
    path = vita / "NerfIncomingIndex.h"
    text = once(path.read_text(), "struct Scope {", """inline NerfCollision::IncomingHash membership;
struct Scope {
    bool hashed = false;""")
    text = once(text, '#include "VitaConfig.h"', '#include "VitaConfig.h"\n#include "collision_perf.h"')
    start = text.index("                std::sort(incoming.")
    end = text.index("                valid=true;", start)
    text = text[:start] + """                static const bool useHash = VitaConfigInt("nav_incoming_hash", 1) != 0;
                hashed = useHash && !previous && membership.Build(incoming);
                if (!hashed) {
                    std::sort(incoming.begin(),incoming.end(),std::less<UNavigationPoint*>{});
                    incoming.erase(std::unique(incoming.begin(),incoming.end()),incoming.end());
                }
""" + text[end:]
    path.write_text(once(text, "result=std::binary_search(", """result=s->hashed ? membership.Contains(goal)
                     : std::binary_search("""))


def bsp_models(bottom):
    # Opt in from TraceTester / OverlapTester only. Decals and any new
    # users of the low-level API still receive the complete hit list.
    for name in ("TraceAABBModel", "TraceRayModel", "OverlapAABBModel"):
        header = bottom / (name + ".h")
        text = once(header.read_text(), "class " + name + "\n{\npublic:",
                    f"""class {name}
{{
    bool compact;
public:
    explicit {name}(bool onePerActor=false) : compact(onePerActor) {{}}""")
        header.write_text(text)
        path = bottom / (name + ".cpp")
        text = path.read_text()
        if name == "OverlapAABBModel":
            # All fractions are 0, so the first world hit is final.
            text = once(text, "hits.push_back({ 0.0f, normal, Owner, node, node });",
                        """hits.push_back({ 0.0f, normal, Owner, node, node });
                if (compact && Owner) return;""")
            text = once(text, "if (node->Back >= 0 && side >= 0)",
                        """if (compact && Owner && !hits.empty()) return;
    if (node->Back >= 0 && side >= 0)""")
        else:
            text = once(text, '#include "Precomp.h"', '#include "Precomp.h"\n#include "collision_perf.h"')
            text = once(text, "std::stable_sort(hits.begin(), hits.end(),",
                        "if (!compact || !Owner) std::stable_sort(hits.begin(), hits.end(),")
            # Scope to the standard traversal, excluding VitaTraceFirst.
            i = text.index("void " + name + "::Trace(")
            text = text[:i] + once(text[i:], "hits.push_back(hit);",
                                   "NerfCollision::Append(hits, hit, compact);")
            if name == "TraceAABBModel":
                # The top-level sweep has tmin=0. A zero hit is unbeatable.
                text = once(text, "NerfCollision::Append(hits, hit, compact);",
                            """NerfCollision::Append(hits, hit, compact);
                    if (compact && Owner && tmin >= 0 && hit.Fraction == 0) return;""")
        path.write_text(text)


def callers(top):
    trace = top / "TraceTest.cpp"
    text = once(trace.read_text(), '#include "TraceTest.h"', '#include "TraceTest.h"\n#include "collision_perf.h"')
    # Read the toggle on the engine thread, before publishing a job.
    text = once(text, "bool failed=false;", "bool compact=NerfCollision::Compact();\n        bool failed=false;")
    text = once(text, "TraceAABBModel tracer;", "TraceAABBModel tracer(compact);")
    for anchor in ("TraceRayModel tracemodel;\n\t\t\tCollisionHitList worldHits",
                   "TraceRayModel tracemodel;\n\t\t\tbrushHits",
                   "TraceAABBModel tracemodel;"):
        text = once(text, anchor, anchor.replace("tracemodel;", "tracemodel(NerfCollision::Compact());"))
    trace.write_text(text)

    overlap = top / "OverlapTest.cpp"
    text = once(overlap.read_text(), '#include "OverlapTest.h"', '#include "OverlapTest.h"\n#include "collision_perf.h"')
    for variable in ("overlapmodel", "test"):
        text = once(text, f"OverlapAABBModel {variable};",
                    f"OverlapAABBModel {variable}(NerfCollision::Compact());")
    text = once(text, "std::stable_sort(hits.begin(), hits.end(),",
                "NerfCollision::StableOrder(hits.begin(), hits.end(),")
    start = text.index("Array<UActor*> OverlapTester::CollidingActors(")
    end = text.index("Array<UActor*> OverlapTester::EncroachingActors(", start)
    scans = text[start:end]
    # Both non-reentrant scans stamp the candidate before the pure
    # overlap test. EncroachingActors has a different stamp, leave it alone.
    stamp = "actor->Collision.CheckCounter = checkCounter;"
    duplicate = "std::set<UActor*> seenActors;"
    if scans.count(stamp) != 2 or scans.count(duplicate) != 2:
        raise RuntimeError("Unexpected overlap scan structure")
    scans = scans.replace(duplicate, "if (NerfCollision::Compact()) return hits;\n\t" + duplicate)
    overlap.write_text(text[:start] + scans + text[end:])


def apply(root):
    vita = root / "vita"
    collision = root / "src/engine/SurrealEngine/Collision"
    shutil.copyfile(Path(__file__).with_suffix(".h"), vita / "collision_perf.h")
    incoming_index(vita)
    bsp_models(collision / "BottomLevel")
    callers(collision / "TopLevel")
    with (vita / "render.cfg").open("a") as cfg:
        cfg.write("collision_compact=1\nnav_incoming_hash=1\n")
    print("B39: compact BSP/overlap results and exact walking membership index.")


if __name__ == "__main__":
    apply(Path(sys.argv[1]).resolve())
