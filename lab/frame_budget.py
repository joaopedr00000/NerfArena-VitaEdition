#!/usr/bin/env python3
"""Strict frame-budget report. Emulator results are not hardware benchmarks."""
import argparse
import json
import math
import re
import statistics
from pathlib import Path

def analyze(text, level='PM-Amateur'):
    # Identify gameplay from the actual map load and original WarBots startup.
    # Exclude menu intervals and the first two full blocks after all bots spawn.
    map_ok=False
    bots=set()
    menu=False
    warmup=2
    averages=[]
    exact=[]
    gaps=0
    prev=None
    for line in text.splitlines():
        if "LoadMap "+level in line and ": start:" in line:
            map_ok=True
            bots.clear()
            warmup=2
            prev=None
        if map_ok and "auto startup begin" in line:
            bots.add(line.split("auto startup begin")[0].split()[-1])
        if "entering UWindow state" in line: menu=True
        if "leaving UWindow state" in line: menu=False; warmup=2; prev=None
        ready=map_ok and len(bots)>=4 and not menu
        m=re.search(r"frame (\d+), per frame: engine ([\d.]+) ms, picture ([\d.]+) ms .*?present ([\d.]+) ms",line)
        if m and ready:
            if warmup: warmup-=1
            else:
                frame=int(m[1]); ms=sum(map(float,m.groups()[1:]))
                if ms>0: averages.append((frame,1000/ms))
        m=re.search(r"B(?:12|13) lab: frame=(\d+) n=(\d+) p99_ms=([\d.]+) max_ms=([\d.]+) over_33ms=(\d+) jobs_main=(\d+) jobs_worker1=(\d+) jobs_worker2=(\d+)",line)
        if m and ready and warmup==0:
            frame,n=int(m[1]),int(m[2])
            if prev is not None and frame-prev!=n: gaps+=1
            prev=frame
            exact.append((n,float(m[3]),float(m[4]),int(m[5]),int(m[6]),int(m[7]),int(m[8])))
    n=sum(x[0] for x in exact)
    late=sum(x[3] for x in exact)
    worst=max((x[2] for x in exact),default=None)
    return {"bots":len(bots),"combat_blocks":len(averages),
      "median_block_fps":statistics.median(v for _,v in averages) if averages else None,
      "worst_block_fps":min((v for _,v in averages),default=None),
      "measured_frames":n,"over_33_333ms":late if n else None,
      "max_ms":worst,"worst_block_p99_ms":max((x[1] for x in exact),default=None),
      "jobs":[sum(x[i] for x in exact) for i in (4,5,6)],"gaps":gaps,
      "passes_frame_budget":bool(n>=1800 and late==0 and gaps==0 and worst is not None and worst<=1000/30)}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("log",type=Path)
    a=p.parse_args()
    result=analyze(a.log.read_text(errors="replace"))
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["passes_frame_budget"] else 1)
