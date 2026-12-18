#!/usr/bin/env python3
"""Private LAN discovery/handshake diagnostic. No public traffic or gameplay."""
import argparse
import ipaddress
import secrets
import socket
import struct
import time

PORTS=(17775,17776,17777)
PACKET=struct.Struct("<4sBBHIII")
PRIVATE=tuple(ipaddress.ip_network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))

def private(ip):
    return any(ip in n for n in PRIVATE)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--interface",required=True,help="PC private IPv4 with prefix, e.g. 192.168.1.10/24")
    ap.add_argument("--join",type=int,help="Join a discovered lobby by displayed number")
    args=ap.parse_args()
    nic=ipaddress.IPv4Interface(args.interface)
    if not private(nic.ip) or not 16<=nic.network.prefixlen<=30:ap.error("private /16–/30 interface required")
    def allowed(addr):
        ip=ipaddress.IPv4Address(addr)
        return private(ip) and ip in nic.network and ip not in (nic.ip,nic.network.broadcast_address,nic.network.network_address)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.bind((str(nic.ip),0));s.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);s.settimeout(.2)
        s.sendto(b"REPORTQUERY",(str(nic.network.broadcast_address),PORTS[0]))
        found=set();end=time.monotonic()+3
        while time.monotonic()<end:
            try:data,src=s.recvfrom(256)
            except socket.timeout:continue
            if data==b"nerfarena 17776" and src[1]==PORTS[0] and allowed(src[0]):found.add(src[0])
        peers=sorted(found)
        for i,addr in enumerate(peers,1):
            s.sendto(b"\\status\\",(addr,PORTS[1]))
            print(f"LAN lobby {i} (private address hidden)")
        if not peers:print("No B67 lobby discovered.")
        if args.join is None:return
        if not 1<=args.join<=len(peers):ap.error("invalid lobby number")
        endpoint=(peers[args.join-1],PORTS[2]);client=secrets.randbelow(0xffffffff)+1;token=0;joined=False
        def send(kind):s.sendto(PACKET.pack(b"NV67",1,kind,0,client,token,0),endpoint)
        last=time.monotonic();next_send=last
        try:
            while time.monotonic()-last<5:
                now=time.monotonic()
                if now>=next_send:
                    send(5 if joined else 3 if token else 1);next_send=now+.5
                try:data,src=s.recvfrom(256)
                except socket.timeout:continue
                if src!=endpoint or len(data)!=PACKET.size:continue
                magic,ver,kind,res,c,t,zero=PACKET.unpack(data)
                if magic!=b"NV67" or ver!=1 or res or zero or c!=client:continue
                if kind==2 and t and not joined:token=t;next_send=now
                if kind==4 and token and t==token:
                    last=now
                    if not joined:print("Joined diagnostic lobby; Ctrl+C to leave.");joined=True
                if kind==7:print("Lobby full.");return
            print("Lobby disconnected or unavailable.")
        except KeyboardInterrupt:pass
        finally:
            if joined:send(6)
if __name__=="__main__":main()
