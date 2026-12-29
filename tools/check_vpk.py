"""Run from the experimental build workflow or against a local package."""
from pathlib import Path
import struct
import sys
import zipfile

vita = Path(sys.argv[2])
with zipfile.ZipFile(sys.argv[1]) as archive:
    assert archive.testzip() is None
    assert archive.getinfo("eboot.bin").file_size > 0
    for name in ("icon0.png", "livearea/contents/bg.png", "livearea/contents/startup.png",
                 "livearea/contents/template.xml"):
        path = "sce_sys/" + name
        assert archive.read(path) == (vita / path).read_bytes(), path
    cfg = archive.read("data/render.cfg")
    assert cfg == (vita / "render.cfg").read_bytes()
    assert b"practice_loaded=0" in cfg and b"reticle_10=" in cfg
    settings = dict(line.split("=", 1) for line in cfg.decode().splitlines() if "=" in line)
    if len(sys.argv)>3:
        for line in Path(sys.argv[3]).read_text().splitlines():
            if "=" in line:
                key, value = line.split("=",1)
                assert settings.get(key)==value, key
    for key,expected in dict(vsync=0,texture16=1,slide_assist=1,slide_trace=0,slide_exit=1,
                             slide_contact=1,bot_native_ai=1,level_free_actors=0,portal_fx=1,
                             weapon_reticles=1,practice_loaded=0,startup_arena=0,touch_weapons=1).items():
        assert settings[key]==str(expected), key
    sfo = archive.read("sce_sys/param.sfo")
    keys, data, count = struct.unpack_from("<III", sfo, 8)
    values = {}
    for i in range(count):
        key, _, size, _, offset = struct.unpack_from("<HHIII", sfo, 20 + i * 16)
        values[sfo[keys + key:].split(b"\0", 1)[0]] = sfo[data + offset:data + offset + size]
    assert values[b"TITLE_ID"].rstrip(b"\0") == b"NERF00001"
    assert values[b"APP_VER"].rstrip(b"\0") == b"00.75"
    assert settings["cleanup_old_logs"]=="1" and settings["hud_audit"]=="0"
    assert settings["steady_lights75"]=="1" and settings["mover19_fix"]=="1"
    assert settings["fps_lock"]=="60" and settings["render_scale"]=="100"
    for key in (b"TITLE",b"STITLE"):
        assert values[key].rstrip(b"\0")==b"Nerf Arena Blast"
    assert struct.unpack("<I", values[b"ATTRIBUTE2"]) == (12,)
print("B75 VPK, profile, LiveArea and SFO verified")
