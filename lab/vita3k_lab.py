#!/usr/bin/env python3
"""Isolated Linux Vita3K test harness. Requires user-supplied firmware/game data.
Run only with a dedicated lab directory; no copyrighted data is published."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

p=argparse.ArgumentParser()
p.add_argument("--emulator",type=Path,required=True)
p.add_argument("--firmware-fs",type=Path,required=True,help="Existing Vita3K FS root containing vs0")
p.add_argument("--game",type=Path,required=True,help="Original PC installation directory")
p.add_argument("--vpk",type=Path,required=True)
p.add_argument("--out",type=Path,required=True,help="New, empty test directory")
p.add_argument("--backend",choices=("Vulkan","OpenGL"),default="OpenGL")
a=p.parse_args()
for key in ("emulator","firmware_fs","game","vpk","out"):
    setattr(a,key,getattr(a,key).resolve())
if a.out.exists():
    raise SystemExit("--out must not exist; each run is isolated")
if not a.emulator.is_file() or not a.vpk.is_file():
    raise SystemExit("Missing emulator or VPK")
if not (a.firmware_fs/"vs0").is_dir():
    raise SystemExit("Supply an initialized Vita3K firmware filesystem")
if not (a.game/"System").is_dir() or not (a.game/"Maps").is_dir():
    raise SystemExit("Supply the original Nerf PC installation")
for command in ("xdotool","import","Xvfb"):
    if not shutil.which(command):
        raise SystemExit("Missing tool: "+command)
a.out.mkdir(parents=True)
fs=a.out/"fs"
fs.mkdir()
for folder in ("vs0","sa0","ur0","os0","vd0","tm0"):
    src=a.firmware_fs/folder
    if src.is_dir(): shutil.copytree(src,fs/folder)
data=fs/"ux0/data/nerfvita"
shutil.copytree(a.game,data/"game")
for folder in ("app","user"):
    (fs/"ux0"/folder).mkdir(parents=True,exist_ok=True)
cfg=a.out/"config.yml"
cfg.write_text(
    "initial-setup: true\ncheck-for-updates-mode: 0\n"
    "show-live-area-screen: false\ndiscord-rich-presence: false\n"
    "pref-path: "+json.dumps(str(fs))+"\n"
    "backend-renderer: "+a.backend+"\n"
    "keyboard-leftstick-up: KeyW\nkeyboard-rightstick-right: KeyL\n"
    "keyboard-button-r1: KeyE\nkeyboard-button-start: Enter\n"
)
env=os.environ.copy()
env.update(HOME=str(a.out/"home"),XDG_CONFIG_HOME=str(a.out/"home/config"),
           XDG_DATA_HOME=str(a.out/"home/data"),XDG_CACHE_HOME=str(a.out/"home/cache"))
for k in ("HOME","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME"):
    Path(env[k]).mkdir(parents=True,exist_ok=True)
# Ask Xvfb for a free display to avoid collisions.
r,w=os.pipe()
xvfb=subprocess.Popen(["Xvfb","-displayfd",str(w),"-screen","0","1280x800x24"],pass_fds=(w,),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
os.close(w)
with os.fdopen(r) as f: display=f.readline().strip()
if not display:
    xvfb.terminate()
    raise SystemExit("Xvfb did not start")
env["DISPLAY"]=":"+display
report={"backend":a.backend,"boot":False,"input":False,"survived":False}
proc=None
try:
    with (a.out/"emulator.log").open("wb") as log:
        proc=subprocess.Popen([str(a.emulator),"--config-location",str(cfg),"--load-config",
            "--keep-config","--backend-renderer",a.backend,str(a.vpk)],
            cwd=a.emulator.parent,env=env,stdout=log,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+120
        while time.monotonic()<deadline and proc.poll() is None:
            nlog=data/"nerf.log"
            if nlog.is_file() and "the first frame is shown" in nlog.read_text(errors="replace"):
                report["boot"]=True
                break
            time.sleep(1)
        if report["boot"] and proc.poll() is None:
            subprocess.run(["import","-window","root",str(a.out/"before.png")],env=env,check=True)
            # Send guest controller events through the Vita3K keyboard mapping.
            for key in ("w","l","e"):
                subprocess.run(["xdotool","keydown",key],env=env,check=True)
                time.sleep(.8)
                subprocess.run(["xdotool","keyup",key],env=env,check=True)
                time.sleep(.4)
            subprocess.run(["import","-window","root",str(a.out/"after.png")],env=env,check=True)
            time.sleep(10)
            report["survived"]=proc.poll() is None
            trace=data/"input.log"
            if trace.is_file():
                s=trace.read_text(errors="replace")
                # W=87, mouse1=1; right stick separately observed in raw pad log.
                report["input"]=all(f"key {k} 1 " in s and f"key {k} 0 " in s for k in (87,1)) and "look 1 " in s and "look 0 " in s
        report["emulator_exit"]=proc.poll()
finally:
    if proc and proc.poll() is None:
        proc.terminate()
        try: proc.wait(timeout=10)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
    xvfb.terminate()
    for name in ("nerf.log","vita-main.log","frame-trace.log","input.log"):
        src=data/name
        if src.is_file(): shutil.copy2(src,a.out/name)
    (a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
raise SystemExit(0 if all(report[k] for k in ("boot","input","survived")) else 1)
