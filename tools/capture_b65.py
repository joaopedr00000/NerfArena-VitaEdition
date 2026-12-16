#!/usr/bin/env python3
"""Export the first client-to-server UDP datagram from a local PC v300 capture."""
import argparse, ipaddress, subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path)
    p.add_argument("client",type=ipaddress.IPv4Address)
    p.add_argument("server",type=ipaddress.IPv4Address)
    p.add_argument("--port",type=int,default=7777)
    p.add_argument("--output",type=Path,default=Path("nerf-hello.bin"))
    args=p.parse_args()
    private=[ipaddress.IPv4Network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")]
    if not (1<=args.port<=65535 and args.client!=args.server and all(any(a in n for n in private) for a in (args.client,args.server))):
        p.error("use distinct private IPv4 client and server addresses and a valid port")
    filt=f"ip.src=={args.client} && ip.dst=={args.server} && udp.dstport=={args.port}"
    rows=subprocess.check_output(["tshark","-r",str(args.capture),"-Y",filt,"-T","fields","-e","udp.payload"],text=True).splitlines()
    if not rows: p.error("no datagrams: capture from before the original PC client presses Join")
    raw=bytes.fromhex(rows[0].replace(":",""))
    if not 1<=len(raw)<=512:p.error("initial datagram outside supported size")
    with args.output.open("xb") as f:f.write(raw)
    print(f"Exported {len(raw)} bytes to {args.output}; this is a test fixture, not a verified protocol encoder.")
if __name__=="__main__":main()
