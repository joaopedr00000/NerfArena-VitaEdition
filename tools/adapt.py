"""Prepare Nerf B01 from pinned Flipendo and SurrealEngine revisions."""
from pathlib import Path
import sys
import zipfile
import re

root = Path(sys.argv[1]).resolve()
vita = root / "vita"
engine = root / "src/engine"

def replace(path, old, new):
    s = path.read_text()
    if s.count(old) != 1:
        raise RuntimeError(f"{path}: expected exactly one match: {old[:100]}")
    path.write_text(s.replace(old, new, 1))

cmake = vita / "CMakeLists.txt"
for old, new in [
    ("set(VITA_APP_TARGET  flipendo)", "set(VITA_APP_TARGET  nerfvita)"),
    ('"Harry Potter Flipendo"', '"Nerf Arena Blast Vita"'),
    ('"FLPD00001"', '"NERF00001"'),
    ('"00.03"', '"00.01"'),
    ('"ux0:data/flipendo"', '"ux0:data/nerfvita"'),
    ('"hp1"', '"game"'),
    ('"System/HP.exe"', '"System/Nerf.exe"'),
]:
    replace(cmake, old, new)

# Repackage only engine resources, not the Harry Potter LiveArea assets.
shared = vita / "flipendo-vita.cmake"
s = shared.read_text()
s, count = re.subn(r"set\(VITA_VPK_FILES\s+FILE .*?template\.xml\)", "set(VITA_VPK_FILES)", s, count=1, flags=re.S)
assert count == 1, "upstream packaging layout changed"
shared.write_text(s)
resources = engine / "Resources"
assert resources.is_dir()
with zipfile.ZipFile(vita / "SurrealEngine.pk3", "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(resources.rglob("*")):
        if p.is_file():
            z.write(p, p.relative_to(resources).as_posix())
fonts = list(resources.rglob("NotoSans-Regular.ttf"))
bundle = "${CMAKE_CURRENT_LIST_DIR}/SurrealEngine.pk3 ${CMAKE_CURRENT_LIST_DIR}/render.cfg"
if fonts:
    (vita / "NotoSans-Regular.ttf").write_bytes(fonts[0].read_bytes())
    bundle += " ${CMAKE_CURRENT_LIST_DIR}/NotoSans-Regular.ttf"
replace(cmake, "include(${CMAKE_CURRENT_LIST_DIR}/flipendo-vita.cmake)",
        "set(VITA_BUNDLED_FILES " + bundle + ")\ninclude(${CMAKE_CURRENT_LIST_DIR}/flipendo-vita.cmake)")

main = vita / "vita_main.cpp"
replace(main, '\t\t\targs.push_back("--skip-intro");   // HP1\'s New Game storybook', '\t\t\t// Nerf: no Harry Potter intro override')
replace(main, 'Root + "/flipendo.log"', 'Root + "/nerf.log"')
replace(main, 'args.push_back("--fps=30");', 'args.push_back("--fps=60");')
replace(main, 'setenv("HOME", Root, 1);', 'setenv("HOME", Root, 1);\n\t\t\tsetenv("VITA_BENCH", "1", 0);')
replace(main, 'std::remove(VITA_DATA_ROOT "/vita-main.log");', 'std::remove(VITA_DATA_ROOT "/vita-main-prev.log");\n\tstd::rename(VITA_DATA_ROOT "/vita-main.log", VITA_DATA_ROOT "/vita-main-prev.log");\n\tstd::remove(VITA_DATA_ROOT "/nerf-prev.log");\n\tstd::rename(VITA_DATA_ROOT "/nerf.log", VITA_DATA_ROOT "/nerf-prev.log");')
replace(main, 'if (!FolderExists(gameFolder + "/" VITA_GAME_EXE))\n\t\tLog', 'if (!FolderExists(gameFolder + "/" VITA_GAME_EXE) && !FolderExists(gameFolder + "/System/nerf.exe"))\n\t\tLog')
s = main.read_text()
s = re.sub(r"#ifndef VITA_HP2\n\t// The save slot page.*?\n#endif", "", s, count=1, flags=re.S)
s = s.replace('"SE-HP.ini"', '"SE-Nerf.ini"').replace('flipendo: main started', 'nerfvita B01: main started').replace('flipendo: the engine stopped', 'nerfvita: the engine stopped')
s = s.replace('sceKernelCreateThread("flipendo"', 'sceKernelCreateThread("nerfvita"')
# Return nonzero when the engine fails rather than reporting normal termination.
s = s.replace('sceKernelExitProcess(0);\n\treturn 0;', 'sceKernelExitProcess(status);\n\treturn status;')
main.write_text(s)

# Conservative first-run defaults: retain generic renderer optimizations, disable
# HP-specific script replacements and actor throttling until measured in Nerf.
(vita / "render.cfg").write_text(
    "fps_lock=60\nfps_counter=2\ntick_static=1\ntick_far_distance=0\n"
    "tick_far_visible=0\nmesh_lod=0\nuwindow_natives=0\ngri_timer=0\n"
    "skin_cache_age=0\n"
)
# Request 2x MSAA before GL context creation; hardware/SDL support remains unverified.
window = engine / "SurrealWidgets/src/window/sdl2/sdl2_display_window.cpp"
replace(window, "m_GLContext = SDL_GL_CreateContext(Handle.window);",
        "#ifdef __vita__\n\tSDL_GL_SetAttribute(SDL_GL_MULTISAMPLEBUFFERS, 1);\n"
        "\tSDL_GL_SetAttribute(SDL_GL_MULTISAMPLESAMPLES, 2);\n#endif\n\t"
        "m_GLContext = SDL_GL_CreateContext(Handle.window);")
print("B01 source adaptation applied; native build and runtime validation are separate gates.")
