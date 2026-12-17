"""Inventory linked ARM software-division call sites; not a dynamic profiler."""
import argparse
import collections
import csv
import re
import sys

FUNC=re.compile(r"^\s*([0-9a-fA-F]+)\s+<(.+)>:\s*$")
CALL=re.compile(r"\b(?:blx?|b(?:\.w)?)\s+(?:[0-9a-fA-F]+\s+)?<(__aeabi_(?:[iu]div(?:mod)?|[lu]ldivmod|ldivmod)|__divsi3|__udivsi3|__modsi3|__umodsi3|__divdi3|__udivdi3|__moddi3|__umoddi3)(?:[+@][^>]*)?>")
ADDR=re.compile(r"^\s*([0-9a-fA-F]+):")

def parse(lines):
    function="<unknown>"
    for line in lines:
        m=FUNC.match(line)
        if m:
            function=m.group(2)
            continue
        m=CALL.search(line)
        addr=ADDR.match(line)
        if m and addr:
            yield function,addr.group(1),m.group(1)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("disassembly")
    p.add_argument("output")
    a=p.parse_args()
    with open(a.disassembly,errors="replace") as f:
        rows=list(parse(f))
    with open(a.output,"w",newline="") as f:
        w=csv.writer(f)
        w.writerow(("function","address","helper"))
        w.writerows(rows)
    counts=collections.Counter((f,h) for f,_,h in rows)
    print("Static ARM division call sites:",len(rows))
    for (f,h),n in counts.most_common(30):
        print(n,h,f)
    print("Static site counts do not measure runtime frequency or cycles.")

if __name__=="__main__":
    main()
