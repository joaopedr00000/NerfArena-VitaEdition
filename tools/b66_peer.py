#!/usr/bin/env python3
"""Desktop diagnostic peer, interoperable with Vita B66; not a game server."""
import argparse
import ipaddress
import secrets
import socket
import struct
import time
from pathlib import Path

WIRE=struct.Struct("<4sBBBBIIII")
TIMEOUT=1.8
PERIOD=0.033333
PRIVATE=tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))

def config(path):
    tokens=path.read_text().split()
    if len(tokens)<6 or (len(tokens)-3)%3:raise ValueError("invalid config length")
    room,ident,mode=map(int,tokens[:3])
    if not 0<room<=0xffffffff or not 1<=ident<=8 or not -1<=mode<=8:raise ValueError("invalid header")
    roster={}
    for i in range(3,len(tokens),3):
        pid,ip,port=int(tokens[i]),ipaddress.IPv4Address(tokens[i+1]),int(tokens[i+2])
        addr=(str(ip),port)
        if not 1<=pid<=8 or pid in roster or addr in roster.values() or not 1<=port<=65535 or not (ip.is_loopback or any(ip in net for net in PRIVATE)):
            raise ValueError("invalid roster")
        roster[pid]=addr
    if ident not in roster:raise ValueError("missing own endpoint")
    return room,ident,mode,roster

def run(path):
    room,ident,mode,roster=config(path)
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    sock.bind(roster[ident]);sock.setblocking(False)
    boot=secrets.randbelow(0xffffffff)+1;seq=0;peers={}
    start=time.monotonic();report=start-1
    print("B66 lab peer (not gameplay)",flush=True)
    with sock:
        while True:
            t=time.monotonic()
            for _ in range(32):
                try: data,addr=sock.recvfrom(WIRE.size+1)
                except BlockingIOError:break
                if len(data)!=WIRE.size:continue
                magic,ver,pid,bots,host,r,b,s,z=WIRE.unpack(data)
                if (magic!=b"NV66" or ver!=1 or pid==ident or roster.get(pid)!=addr or
                    bots>8 or host>8 or r!=room or not b or not s or z):continue
                old=peers.get(pid)
                if old and t-old[0]<TIMEOUT and (b!=old[1] or s<=old[2]):continue
                peers[pid]=(t,b,s)
            live=sorted([ident]+[pid for pid,val in peers.items() if t-val[0]<TIMEOUT])
            host=live[0] if t-start>=2 else 0
            bots=min(8-len(live),max(0,4-len(live)) if mode<0 else mode)
            seq=seq%0xffffffff+1
            msg=WIRE.pack(b"NV66",1,ident,bots,host,room,boot,seq,0)
            for pid,addr in roster.items():
                if pid!=ident:sock.sendto(msg,addr)
            if t-report>=1:
                owners=",".join(str(live[i%len(live)]) for i in range(bots))
                print(f"id={ident} host_candidate={host} humans={len(live)} target_bots={bots} bot_owner_plan={owners}",flush=True)
                report=t
            time.sleep(max(0,PERIOD-(time.monotonic()-t)))

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config",type=Path)
    try:run(ap.parse_args().config)
    except KeyboardInterrupt:pass
