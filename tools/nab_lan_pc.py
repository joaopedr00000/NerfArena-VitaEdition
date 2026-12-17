"""Local-only NAB UDP diagnostic: echo or capture a single PC client session.

Use only a server and client you control. No public server traffic.
"""
import argparse
import ipaddress
import json
from pathlib import Path
import select
import socket
import time

def local_ip(value):
    ip=ipaddress.IPv4Address(value)
    if not (ip.is_loopback or any(ip in ipaddress.IPv4Network(n) for n in
        ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))):
        raise argparse.ArgumentTypeError("local/private IPv4 only")
    return str(ip)

def port(value):
    n=int(value)
    if not 1<=n<=65535: raise argparse.ArgumentTypeError("invalid port")
    return n

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="mode",required=True)
    e=sub.add_parser("echo")
    e.add_argument("--bind",type=local_ip,required=True)
    e.add_argument("--port",type=port,default=4444)
    c=sub.add_parser("capture")
    c.add_argument("--server",type=local_ip,required=True)
    c.add_argument("--server-port",type=port,default=4444)
    c.add_argument("--port",type=port,default=4446)
    c.add_argument("--output",type=Path,default=Path("nab-capture"))
    args=p.parse_args()
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as front:
        front.bind((args.bind if args.mode=="echo" else "127.0.0.1",args.port))
        print("Listening:",front.getsockname(),flush=True)
        if args.mode=="echo":
            while True:
                data,peer=front.recvfrom(64)
                if len(data)==16 and data.startswith(b"NABECHO1"):
                    front.sendto(data,peer)
                    print("Echo",peer,flush=True)
        args.output.mkdir(parents=True,exist_ok=False)
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as back, \
             (args.output/"trace.jsonl").open("w",encoding="utf-8") as trace:
            back.connect((args.server,args.server_port))
            client=None; first=True; start=time.monotonic()
            print("Connect original PC client to 127.0.0.1:"+str(args.port),flush=True)
            while True:
                readable,_,_=select.select([front,back],[],[],1)
                for src in readable:
                    if src is front:
                        data,peer=front.recvfrom(65535)
                        if client is None: client=peer
                        if peer!=client: continue
                        direction="client_to_server"
                        if first:
                            (args.output/"nerf-hello.bin").write_bytes(data)
                            first=False
                        back.send(data)
                    else:
                        data=back.recv(65535)
                        if client is None: continue
                        direction="server_to_client"
                        front.sendto(data,client)
                    trace.write(json.dumps({"elapsed_ms":round((time.monotonic()-start)*1000,3),
                        "direction":direction,"size":len(data),"hex":data.hex()})+"\n")
                    trace.flush()
                    print(direction,len(data),flush=True)

if __name__=="__main__":
    try: main()
    except KeyboardInterrupt: pass
