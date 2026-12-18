"""Run four desktop peers over actual localhost UDP, kill host, check failover."""
import subprocess
import tempfile
import time
import socket
import sys
from pathlib import Path

def main():
    script=Path(__file__).with_name("b66_peer.py")
    reservations=[socket.socket(socket.AF_INET,socket.SOCK_DGRAM) for _ in range(4)]
    for s in reservations:s.bind(("127.0.0.1",0))
    ports=[s.getsockname()[1] for s in reservations]
    for s in reservations:s.close()
    with tempfile.TemporaryDirectory() as d:
        path=Path(d);procs=[];logs=[]
        binary=path/"peer"
        subprocess.run(["g++","-std=c++17","-O2","-Wall","-Wextra","-Werror","-pthread",str(script.with_name("b66_host_peer.cpp")),"-o",str(binary)],check=True)
        roster="".join(f"{i+1} 127.0.0.1 {port}\n" for i,port in enumerate(ports))
        try:
            for i in range(1,5):
                cfg=path/f"{i}.cfg";cfg.write_text(f"12345 {i} -1\n"+roster)
                log=path/f"{i}.log";logs.append(log)
                with log.open("w") as out:
                    cmd=[str(binary),str(cfg)] if i<=3 else [sys.executable,str(script),str(cfg)]
                    procs.append(subprocess.Popen(cmd,stdout=out,stderr=subprocess.STDOUT))
            def wait(indices,pattern,timeout=10):
                deadline=time.monotonic()+timeout
                while time.monotonic()<deadline:
                    if all(pattern in logs[i].read_text() for i in indices):return
                    if any(procs[i].poll() is not None for i in indices):break
                    time.sleep(.1)
                raise AssertionError([logs[i].read_text() for i in indices])
            wait(range(4),"host_candidate=1 humans=4 target_bots=0")
            procs[0].terminate();procs[0].wait(timeout=5)
            wait(range(1,4),"host_candidate=2 humans=3 target_bots=1")
            print("4 real UDP peers: 0 bots at 4, host candidate migration 1 -> 2 and 1 bot after disconnect")
        finally:
            for p in procs:
                if p.poll() is None:p.terminate()
            for p in procs:p.wait(timeout=5)
if __name__=="__main__":main()
