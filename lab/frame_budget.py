#!/usr/bin/env python3
"""Strict frame-budget report. Emulator results are not hardware benchmarks."""
import argparse
import json
import re
import statistics
from pathlib import Path

AVERAGE = re.compile(r"frame (\d+), per frame: engine ([\d.]+) ms, picture ([\d.]+) ms .*?present ([\d.]+) ms")
EXACT = re.compile(r"B(?:12|13|14|15|16|17|18|19) lab: frame=(\d+) n=(\d+) p99_ms=([\d.]+) max_ms=([\d.]+) over_33ms=(\d+) jobs_main=(\d+) jobs_worker1=(\d+) jobs_worker2=(\d+)")
MAP_START = re.compile(r"LoadMap ([^ :]+): start:")
BOT = re.compile(r"(\S+) auto startup begin")

def analyze(text, level='PM-Amateur'):
    active=False
    bots=set()
    peak_bots=0
    menu=False
    averages=[]
    exact=[]
    avg_warmup=2
    exact_warmup=2
    gaps=0
    prev=None
    consecutive=0
    longest=0
    for line in text.splitlines():
        m=MAP_START.search(line)
        if m:
            active=m[1].removesuffix('.nrf').casefold()==level.removesuffix('.nrf').casefold()
            bots.clear()
            avg_warmup=exact_warmup=2
            consecutive=0
            prev=None
        m=BOT.search(line)
        if active and m:
            bots.add(m[1]); peak_bots=max(peak_bots,len(bots))
        if 'entering UWindow state' in line:
            menu=True
            consecutive=0
            prev=None
        if 'leaving UWindow state' in line:
            menu=False
            avg_warmup=exact_warmup=2
            consecutive=0
            prev=None
        if not(active and len(bots)>=4 and not menu): continue
        m=AVERAGE.search(line)
        if m:
            if avg_warmup: avg_warmup-=1
            else:
                ms=sum(map(float,m.groups()[1:]))
                if ms>0: averages.append((int(m[1]),1000/ms))
        m=EXACT.search(line)
        if m:
            if exact_warmup:
                exact_warmup-=1
                continue
            frame,n=int(m[1]),int(m[2])
            if prev is not None and frame-prev!=n:
                gaps+=1
                consecutive=0
            prev=frame
            p99,worst,late=float(m[3]),float(m[4]),int(m[5])
            if n!=120 or not(0<p99<=worst) or not(0<=late<=n):
                gaps+=1
                consecutive=0
                continue
            exact.append((n,p99,worst,late,int(m[6]),int(m[7]),int(m[8])))
            consecutive+=n
            longest=max(longest,consecutive)
    n=sum(x[0] for x in exact)
    late=sum(x[3] for x in exact)
    worst=max((x[2] for x in exact),default=None)
    return {'bots':peak_bots,'combat_blocks':len(averages),
        'median_block_fps':statistics.median(v for _,v in averages) if averages else None,
        'worst_block_fps':min((v for _,v in averages),default=None),
        'measured_frames':n,'longest_contiguous_frames':longest,'over_33_333ms':late if n else None,
        'max_ms':worst,'worst_block_p99_ms':max((x[1] for x in exact),default=None),
        'jobs':[sum(x[i] for x in exact) for i in (4,5,6)],'gaps':gaps,
        'passes_frame_budget':bool(longest>=1800 and late==0 and gaps==0 and worst is not None and worst<=1000/30)}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('log',type=Path)
    p.add_argument('--level',default='PM-Amateur')
    a=p.parse_args()
    result=analyze(a.log.read_text(errors='replace'),a.level)
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passes_frame_budget'] else 1)
