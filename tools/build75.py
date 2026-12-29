"""Incremental B75 release build in the configured VitaSDK workspace."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile

base=Path(__file__).resolve().parents[1]
os.chdir(base)
name=os.getenv("NERF_CONTAINER","nerf75-local-jp")
dest=os.getenv("NERF_DEST","/workspace/work/flipendo")
root=Path("work/flipendo")

def docker(*args,**kwargs):
    subprocess.run(["docker",*args],check=True,**kwargs)

docker("start",name)
files=[line[6:] for line in Path("tools/b75.patch").read_text(encoding="utf8").splitlines()
       if line.startswith("+++ b/")]
files.extend(["vita/nerf75.h","vita/apply_fixes.sh"])
assert "vita/render.cfg" in files and "vita/vita_main.cpp" in files
with open("work/b75-sync.tar","w+b") as data:
    with tarfile.open(fileobj=data,mode="w") as tar:
        for path in files:
            tar.add(root/path,path)
    data.seek(0)
    docker("exec","-i","-w",dest,name,"python3","-c",'''
from pathlib import Path
import tarfile
with tarfile.open(fileobj=__import__("sys").stdin.buffer,mode="r|") as tar:
    for item in tar:
        path=Path(item.name)
        assert item.isfile() and not path.is_absolute() and ".." not in path.parts
        payload=tar.extractfile(item).read()
        if not path.exists() or path.read_bytes()!=payload:
            path.write_bytes(payload)
''',stdin=data)
if "--sync" in sys.argv:
    sys.exit(0)
assert dest=="/workspace/work/flipendo"
docker("exec",name,"bash","-ec",'''export VITASDK=/usr/local/vitasdk
export PATH="$VITASDK/bin:$PATH"
cd /workspace/work/flipendo/vita
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DVITA_LTO=ON -DVITA_HEAP_MB=256 -DVITA_EXTRA_MEMORY=ON -DVITA_AGGRESSIVE=ON -DVITA_NO_SAFE_STATICS=OFF -DVITA_GAME_DEBUG=OFF
for pad in current 57344 24576 32768; do
    if [ "$pad" != current ]; then cmake -S . -B build -DVITA_TEXT_PAD_BYTES="$pad"; fi
    if cmake --build build -j2 > /tmp/nerf75-build.log 2>&1; then tail -6 /tmp/nerf75-build.log; exit 0; fi
    tail -35 /tmp/nerf75-build.log
    grep -Fq "segment 1 overlaps" /tmp/nerf75-build.log || exit 1
done
exit 1''')
tmp=base/"work/candidate75.vpk"
vpk=base.parent/"NerfArena-Vita-B75.vpk"
docker("cp",name+":"+dest+"/vita/build/nerfvita.vpk",str(tmp))
subprocess.run([sys.executable,"tools/check_vpk.py",str(tmp),str(root/"vita")],check=True)
tmp.replace(vpk)
vpk.with_suffix(".vpk.sha256").write_text(hashlib.sha256(vpk.read_bytes()).hexdigest()+"  "+vpk.name+"\n")
