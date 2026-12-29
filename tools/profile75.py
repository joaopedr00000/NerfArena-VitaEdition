"""Report actual 120-frame windows, isolating windows crossing map loads."""
import csv
import re
import sys
from pathlib import Path
from collections import Counter

def parse(path):
    current = "boot"
    transition = False
    rows = {}
    for line in path.read_text(errors="replace").splitlines():
        match = re.search(r"Boot: LoadMap (.+?)\.nrf: start:",line)
        if match:
            current = match[1]
            transition = True
        if not re.search(r"\[(FRAME_BUDGET|RENDER_COST|STABILITY|SLOW_COST|HUD_POST|ENGINE_COST)\]",line):
            continue
        data = {k:int(v) for k,v in re.findall(r"(\w+)=(\d+)",line) if k!="mono_us"}
        if "[FRAME_BUDGET]" in line:
            rows[data["frame"]] = dict(map=current,transition=int(transition),
                                       fps=round(data["n"]*1e6/data["total_us"],3))
            transition = False
        if data["frame"] in rows:
            rows[data["frame"]].update(data)
    return list(rows.values())

if __name__=="__main__":
    rows=parse(Path(sys.argv[1]))
    if len(sys.argv)>2:
        with open(sys.argv[2],"w",newline="") as f:
            out=csv.DictWriter(f,fieldnames=dict.fromkeys(k for row in rows for k in row))
            out.writeheader()
            out.writerows(rows)
    for area in ["all","transition",*dict.fromkeys(row["map"] for row in rows)]:
        group=[r for r in rows if area=="all" or ("transition" if r["transition"] else r["map"])==area]
        if not group: continue
        t=Counter()
        for r in group:
            t.update({k:v for k,v in r.items() if isinstance(v,int)})
        print(area,len(group), "fps",round(t["n"]*1e6/t["total_us"],2),
              "<40",sum(r["fps"]<40 for r in group),"work>16.67",t["work_over_16667"],
              "over33",t["over_33333"],"over100",t["over_100000"],
              "max_build_us",max(r.get("max_build_us",0) for r in group))
        print({k:round(t[k+"_us"]/t["n"]/1000,2) for k in
               "tick nav visibility opaque actors hud canvas_actor post gl_wait".split()})
        print({k:v for k,v in t.items() if k.startswith("slow_")})
