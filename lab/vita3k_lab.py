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
p.add_argument("--build",default="B18")
p.add_argument("--profile",choices=("native","scaled","serial","threaded","diagnostic","lighting-off","cache-off","collision-serial","affinity-auto","collision-parallel","affinity-fixed","nav-original","text-original","gpu-original","gpu-088","gpu-trial"),default="native")
p.add_argument("--seconds",type=int,default=120)
p.add_argument("--level",default="PM-Amateur")
a=p.parse_args()
if a.seconds<90 or not __import__("re").fullmatch(r"B[0-9]{2}",a.build):
    p.error("require at least 90 seconds and Bxx build")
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
# Keep every profile isolated; never modify the original game or firmware.
import zipfile
with zipfile.ZipFile(a.vpk) as z:
    app=fs/"ux0/app/NERF00001"
    app.mkdir(parents=True)
    for member in z.infolist():
        dest=(app/member.filename).resolve()
        if not dest.is_relative_to(app.resolve()):
            raise SystemExit("Unsafe VPK archive path")
        z.extract(member,app)
    settings=z.read("data/render.cfg").decode()
profile={"render_scale":100,"mesh_threads":2,"gl_thread":0,"section_timers":0,"probes":0,"lab_metrics":1}
if a.profile=="scaled": profile["render_scale"]=90
if a.profile=="serial": profile["mesh_threads"]=1
if a.profile=="threaded": profile["gl_thread"]=1
if a.profile=="diagnostic": profile.update(section_timers=1,probes=1,script_profile=1,vm_laps=1,probe_every=30)
if a.profile=="lighting-off": profile["classic_light_cache"]=0
if a.profile=="cache-off": profile.update(font_cache=0,vm_front_cache=0)
if a.profile=="collision-serial": profile["collision_parallel"]=0
if a.profile=="affinity-auto": profile["engine_core0"]=0
if a.profile=="collision-parallel": profile["collision_parallel"]=1
if a.profile=="affinity-fixed": profile["engine_core0"]=1
if a.profile=="nav-original": profile["nav_hint"]=0
if a.profile=="text-original": profile["text_size_cache"]=0
if a.profile=="gpu-original": profile["gpu_classic_mesh"]=0
if a.profile=="gpu-088": profile.update(render_scale=88,gpu_classic_mesh=1)
if a.profile=="gpu-trial": profile["gpu_classic_mesh"]=1
cfg_lines={line.split("=",1)[0]:line.split("=",1)[1] for line in settings.splitlines() if "=" in line and not line.startswith("#")}
cfg_lines.update({k:str(v) for k,v in profile.items()})
(data/f"render-{a.build}.cfg").write_text("".join(f"{k}={v}\n" for k,v in cfg_lines.items()))
(data/"args.txt").write_text(f"--level={a.level}\n")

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
report={"backend":a.backend,"profile":a.profile,"build":a.build,"level":a.level,"boot":False,"input":False,"survived":False,"combat":False}
proc=None
try:
    with (a.out/"emulator.log").open("wb") as log:
        proc=subprocess.Popen([str(a.emulator),"--config-location",str(cfg),"--load-config",
            "--keep-config","--backend-renderer",a.backend,"--run","NERF00001"],
            cwd=a.emulator.parent,env=env,stdout=log,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+120
        while time.monotonic()<deadline and proc.poll() is None:
            nlog=data/f"nerf-{a.build}.log"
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
            end=time.monotonic()+a.seconds
            # Repeat a fixed movement/aim/fire pattern; all input goes through Vita3K.
            while time.monotonic()<end and proc.poll() is None:
                for keys in (("w","e"),("l","e"),("w",),("e",)):
                    if proc.poll() is not None or time.monotonic()>=end: break
                    subprocess.run(["xdotool","keydown",*keys],env=env,check=True)
                    time.sleep(1)
                    subprocess.run(["xdotool","keyup",*keys],env=env,check=True)
            report["survived"]=proc.poll() is None
            contents=nlog.read_text(errors="replace")
            from frame_budget import analyze
            report["frame_budget"]=analyze(contents, level=a.level)
            report["combat"]=("LoadMap "+a.level in contents and report["frame_budget"]["bots"]>=4)
            subprocess.run(["import","-window","root",str(a.out/"combat.png")],env=env,check=True)
            trace=data/f"input-{a.build}.log"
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
    for name in (f"nerf-{a.build}.log",f"vita-main-{a.build}.log",f"frame-trace-{a.build}.log",f"input-{a.build}.log",f"render-{a.build}.cfg"):
        src=data/name
        if src.is_file(): shutil.copy2(src,a.out/name)
    (a.out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
raise SystemExit(0 if all(report[k] for k in ("boot","input","survived","combat")) and report.get("frame_budget",{}).get("passes_frame_budget",False) else 1)
