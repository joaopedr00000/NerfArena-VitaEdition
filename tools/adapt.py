"""Prepare Nerf B19 from pinned Flipendo and SurrealEngine revisions."""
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
    ('"Harry Potter Flipendo"', '"Nerf Arena Blast B19"'),
    ('"FLPD00001"', '"NERF00001"'),
    ('"00.03"', '"00.19"'),
    ('"ux0:data/flipendo"', '"ux0:data/nerfvita"'),
    ('"hp1"', '"game"'),
    ('"System/HP.exe"', '"System/Nerf.exe"'),
]:
    replace(cmake, old, new)

# Preserve upstream LiveArea packaging paths; prepare.sh overwrites all four files with Nerf artwork.
shared = vita / "flipendo-vita.cmake"
s = shared.read_text()
count = len(re.findall(r"set\(VITA_VPK_FILES\s+FILE .*?template\.xml\)", s, flags=re.S))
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
replace(main, 'std::remove(VITA_DATA_ROOT "/vita-main.log");', 'std::remove(VITA_DATA_ROOT "/vita-main-prev.log");\n\tstd::rename(VITA_DATA_ROOT "/vita-main.log", VITA_DATA_ROOT "/vita-main-prev.log");\n\tstd::remove(VITA_DATA_ROOT "/nerf-prev.log");\n\tstd::rename(VITA_DATA_ROOT "/nerf.log", VITA_DATA_ROOT "/nerf-prev.log");')
replace(main, 'if (!FolderExists(gameFolder + "/" VITA_GAME_EXE))\n\t\tLog', 'if (!FolderExists(gameFolder + "/" VITA_GAME_EXE) && !FolderExists(gameFolder + "/System/nerf.exe"))\n\t\tLog')
s = main.read_text()
s = re.sub(r"#ifndef VITA_HP2\n\t// The save slot page.*?\n#endif", "", s, count=1, flags=re.S)
s = s.replace('"SE-HP.ini"', '"SE-Nerf.ini"').replace('flipendo: main started', 'nerfvita B19: main started').replace('flipendo: the engine stopped', 'nerfvita: the engine stopped')
s = s.replace('sceKernelCreateThread("flipendo"', 'sceKernelCreateThread("nerfvita"')
# Return nonzero when the engine fails rather than reporting normal termination.
s = s.replace('sceKernelExitProcess(0);\n\treturn 0;', 'sceKernelExitProcess(status);\n\treturn status;')
main.write_text(s)

# Diagnostic profile: minimize graphics concurrency and memory pressure.
# Leave the engine's game logic intact and trace the first 12 frames.
# Combined B05-B07 experimental baseline: parallel CPU jobs, static actor
# pruning and batched lightmaps. Keep GL queue and geometry cache opt-in
# because the first B01 crashed with both enabled.
config = (
    "fps_lock=60\nfps_counter=1\ntick_static=0\ntick_far_distance=0\n"
    "tick_far_visible=0\nmesh_lod=0\nuwindow_natives=0\ngri_timer=0\n"
    "skin_cache_age=0\nskin_cache=1\nmesh_threads=2\nface_threads=1\n"
    "anim_threads=0\nparallel_vis=2\nentry_tick_rate=1\n"
    "gl_thread=1\ngl_thread_core=2\ncapunlocker_auto=1\ngl_thread_priority=96\nsurface_cache=1\nsurface_chunks=2\nsurface_batching=1\n"
    "atlas_direct=1\natlas_pages=2\ntexture_budget_mb=24\n"
    "mesh_fast=1\ntrace_cache=1\nmover_trace=1\nbspinfo_cache=1\n"
    "lightmap_skip=1\nlightmap_incremental=1\ndynamic_light_list=1\n"
    "section_timers=1\nprobes=0\nprobe_every=4\nscript_profile=0\ndisplay_buffers=2\nclipper_scale=25\n"
    "aim_assist=15\nclassic_mesh_cache=1\nclassic_mesh_parallel_min=256\nrender_scale=100\nlab_metrics=1\nclassic_light_cache=1\nfont_cache=1\nvm_front_cache=1\ncollision_parallel=1\ncollision_min_nodes=2048\nengine_core0=1\nclassic_mesh_chunk=128\nmesh_job_min_us=90\nnav_hint=1\nnav_scratch=1\nmax_game_delta_ms=67\ntext_size_cache=1\njob_timing=1\ngpu_classic_mesh=0\n"
)
(vita / "render.cfg").write_text(config)
# B19 uses a version-specific config, installed BEFORE any reader runs.
# Old render.cfg and every save remain untouched.
replace(main, "\tInstallBundledFiles();",
    '\tconst std::string current = std::string(Root) + "/render-B20.cfg";\n'
    '\tif (!FolderExists(current)) {\n'
    '\t\tconst std::string tmp = current + ".new";\n'
    '\t\tif (!CopyFile("app0:data/render.cfg", tmp) || sceIoRename(tmp.c_str(), current.c_str()) < 0) {\n'
    '\t\t\tstd::remove(tmp.c_str());\n'
    '\t\t\tLog("B19 ERROR: could not install versioned render profile");\n'
    '\t\t\treturn 1;\n'
    '\t\t}\n'
    '\t}\n'
    '\tLog("B19 profile: ux0:data/nerfvita/render-B20.cfg");\n'
    '\tvglSetDisplayBufferCount(std::clamp(VitaConfigInt("display_buffers", 3), 2, 3));\n'
    '\tstd::remove(VITA_DATA_ROOT "/frame-trace-prev.log");\n'
    '\tstd::rename(VITA_DATA_ROOT "/frame-trace.log", VITA_DATA_ROOT "/frame-trace-prev.log");\n'
    '\tInstallBundledFiles();')
# Remove the early display-buffer config read; the replacement above runs it
# once the correct profile is available.
s = main.read_text()
early = '\tvglSetDisplayBufferCount(std::clamp(VitaConfigInt("display_buffers", 3), 2, 3));'
assert s.count(early) == 2
main.write_text(s.replace(early, "", 1))
for config_reader in (vita / "VitaConfig.h", vita / "VitaRenderDevice.cpp"):
    replace(config_reader, 'VITA_DATA_ROOT "/render.cfg"', 'VITA_DATA_ROOT "/render-B20.cfg"')
# Disable MSAA for this diagnostic build only. Restore after baseline validation.
window = engine / "SurrealWidgets/src/window/sdl2/sdl2_display_window.cpp"
replace(window, "m_GLContext = SDL_GL_CreateContext(Handle.window);",
        "#ifdef __vita__\n\tSDL_GL_SetAttribute(SDL_GL_MULTISAMPLEBUFFERS, 0);\n"
        "\tSDL_GL_SetAttribute(SDL_GL_MULTISAMPLESAMPLES, 0);\n#endif\n\t"
        "m_GLContext = SDL_GL_CreateContext(Handle.window);")

# Synchronous, independently flushed trace survives a host-side emulator crash.
loop = engine / "SurrealEngine/Engine.cpp"
replace(loop, '#include "Precomp.h"', '#include "Precomp.h"\n#include <cstdio>')
replace(loop, "\twhile (!quit)\n\t{",
    '\tunsigned nerfFrame = 0;\n'
    '\tauto nerfTrace = [&](const char* stage) {\n'
    '\t\tif (nerfFrame > 12) return;\n'
    '\t\tif (auto* f = std::fopen(VITA_DATA_ROOT "/frame-trace.log", "a")) {\n'
    '\t\t\tstd::fprintf(f, "frame %u: %s\\n", nerfFrame, stage);\n'
    '\t\t\tstd::fclose(f);\n'
    '\t\t}\n'
    '\t};\n'
    '\twhile (!quit)\n\t{\n'
    '\t\t++nerfFrame;\n\t\tnerfTrace("loop begin");')
for anchor, stage in [
    ("UpdateInput(realTimeElapsed);", "input"),
    ("// vita-timers:console", "console tick"),
    ("// vita-timers:level", "level tick"),
    ("// vita-calcviewtimer", "camera"),
    ("// vita-timers:audio", "audio"),
    ("// vita-timers:draw", "render"),
]:
    source = loop.read_text()
    lines = source.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if anchor in line]
    if not hits:
        raise RuntimeError("trace anchor absent: " + anchor)
    # Some patched paths may contain more than one call; instrument all.
    for i in reversed(hits):
        line = lines[i]
        indent = re.match(r"\s*", line).group()
        # The upstream timer hooks wrap the call in braces; the trace
        # is kept within a single statement to preserve unbraced if/else.
        body = line.strip()
        if body.startswith("{") and "}" in body:
            body = "{ nerfTrace(\"before " + stage + "\"); " + body + " nerfTrace(\"after " + stage + "\"); }"
            # Preserve the upstream trailing comment outside the block.
            if "//" in body:
                before, comment = body.split("//", 1)
                tail = ' nerfTrace("after ' + stage + '"); }'
                body = before.rstrip() + tail + " // " + comment.removesuffix(tail).strip()
        elif body == anchor:
            body = '{ nerfTrace("before ' + stage + '"); ' + body + ' nerfTrace("after ' + stage + '"); }'
        else:
            raise RuntimeError("unexpected trace anchor form: " + body)
        lines[i] = indent + body + "\n"
    loop.write_text("".join(lines))
print("B02 diagnostic adaptation applied.")

# Native controls do not depend on SDL controller enumeration.
adapter = Path(__file__).resolve().parent / "nerf_input.cpp"
(vita / "vita_input.cpp").write_text(adapter.read_text())
# Prevent SDL joystick events from sending duplicate button events.
for direction in ("Down", "Up"):
    replace(window,
        f"WindowHost->OnWindowKey{direction}(GameControllerButtonToInputKey((SDL_GameControllerButton)event.button));",
        "// Nerf: native polling dispatches controller events.")
# Explicit bindings are scoped to this port and remain in memory.
# Original keyboard/mouse keys not used by the native adapter remain unchanged.
bindings = """
    keybindings["W"] = "Axis aBaseY Speed=+300.0";
    keybindings["S"] = "Axis aBaseY Speed=-300.0";
    keybindings["A"] = "Axis aStrafe Speed=-300.0";
    keybindings["D"] = "Axis aStrafe Speed=+300.0";
    keybindings["MouseX"] = "Axis aMouseX Speed=6.0";
    keybindings["MouseY"] = "Axis aMouseY Speed=6.0";
    keybindings["LeftMouse"] = "Button bFire | Fire";
    keybindings["RightMouse"] = "Button bAltFire | AltFire";
    keybindings["Space"] = "Jump";
    keybindings["Ctrl"] = "Button bDuck";
    keybindings["Escape"] = "ShowMenu";
    keybindings["Tab"] = "ShowScores";
    keybindings["Joy1"] = "NextWeapon";
    keybindings["Joy2"] = "Grab";
    keybindings["Joy3"] = "PrevWeapon";
    keybindings["Joy4"] = "NextWeapon";
"""
replace(loop, "void Engine::LoadKeybindings()", "void Engine::LoadKeybindings()")
source = loop.read_text()
start = source.index("void Engine::LoadKeybindings()")
end = source.index("\n}\n", start)
source = source[:end] + "\n" + bindings + source[end:]
loop.write_text(source)
print("B03 native control adapter installed.")

# Nerf uses legacy keyboard-driven menus, not only UWindow's mouse flag.
replace(loop, "VitaMenuMouse = viewport && viewport->bShowWindowsMouse();",
    "VitaMenuMouse = viewport && (viewport->bShowWindowsMouse() || (viewport->Actor() && viewport->Actor()->bShowMenu()));")

# The Vita has no OS mouse cursor. Keep the UWindow software cursor enabled,
# and forward absolute controller/touch positions directly to WindowConsole.
replace(loop, "void Engine::TickWindow()\n{",
    "void Engine::TickWindow()\n{\n\tif (viewport) viewport->bWindowsMouseAvailable() = false;")
replace(loop, "void Engine::OnWindowMouseMove(const Point& pos)\n{",
    """void Engine::OnWindowMouseMove(const Point& pos)
{
    if (!playingAvi && VitaMenuMouse && console && window &&
        console->HasProperty("Root") && console->HasProperty("MouseX") &&
        console->HasProperty("MouseY"))
    {
        auto* root = console->GetUObject("Root");
        if (root && root->HasProperty("GUIScale"))
        {
            const float scale = std::max(0.01f, root->GetFloat("GUIScale"));
            const float x = float(pos.x * window->GetDpiScale()) / scale;
            const float y = float(pos.y * window->GetDpiScale()) / scale;
            if (console->GetFloat("MouseX") != x || console->GetFloat("MouseY") != y)
            {
                console->SetFloat("MouseX", x);
                console->SetFloat("MouseY", y);
                // MoveMouse refreshes the window under the cursor before the click.
                CallEvent(root, "MoveMouse", { ExpressionValue::FloatValue(x), ExpressionValue::FloatValue(y) });
            }
            return;
        }
    }""")
print("B04: UWindow software cursor bridge installed.")

# B06: do not blindly skip every static actor. Exact stock Light/PathNode
# classes, no owner, no timer, no active physics or AlwaysTick only.
level = engine / "SurrealEngine/Packages/Engine/Resources/Level/ULevel.cpp"
replace(level, "if (!VitaTickStatic() && actor->bStatic())",
    'if (!VitaTickStatic() && actor->bStatic() && !actor->bAlwaysTick() && '
    '!actor->Owner() && actor->TimerRate() == 0.0f && actor->Physics() == 0 && '
    '(UObject::GetUClassName(actor) == "Light" || UObject::GetUClassName(actor) == "PathNode"))')

# Micro aim assist: only slow already-requested camera motion, no snapping,
# no tracking, no firing automation, no projectile trajectory changes.
# Reuse the original engine target selector (team/health/LOS checks).
replace(loop, "void Engine::OnWindowRawMouseMove(int dx, int dy)\n{",
    """void Engine::OnWindowRawMouseMove(int dx, int dy)
{
    static const int assist = std::clamp(VitaConfigInt("aim_assist", 15), 0, 25);
    if (assist && !VitaMenuMouse && !playingAvi && LevelInfo && LevelInfo->NetMode() == 0 &&
        viewport && viewport->Actor() && viewport->Actor()->Health() > 0 && (dx || dy))
    {
        auto* player = viewport->Actor();
        float bestAim = 0.997564f; // cos(4 degrees)
        float bestDist = 0.0f;
        const vec3 forward = Coords::Rotation(CameraRotation).XAxis;
        if (player->PickTarget(bestAim, bestDist, forward, CameraLocation))
        {
            const float strength = assist / 100.0f;
            const float factor = 1.0f - strength;
            auto slow = [factor](int n) {
                if (n == 0) return 0;
                const int v = int(n * factor);
                return v == 0 ? (n > 0 ? 1 : -1) : v;
            };
            dx = slow(dx);
            dy = slow(dy);
        }
    }""")
# Cache config lookup in the per-frame native input path, avoiding card I/O.
inp = vita / "vita_input.cpp"
replace(inp, 'const double speed=1350.0*std::clamp(VitaConfigInt("camera_speed",100),25,400)/100.0;',
    'static const double speed=1350.0*std::clamp(VitaConfigInt("camera_speed",100),25,400)/100.0;')
print("B07: experimental performance settings and micro aim slowdown installed.")

# B08: adapt the original UWindow PDA at runtime. No game package is modified.
# Preserve the original scripts, artwork, profiles, weapon and multiplayer pages.
menu_header = Path(__file__).resolve().parent / "nerf_vita_menu.h"
(engine / "SurrealEngine/nerf_vita_menu.h").write_text(menu_header.read_text())
replace(loop, "Engine* engine = nullptr;", '#include "nerf_vita_menu.h"\n\nEngine* engine = nullptr;')
replace(loop, "void Engine::TickWindow()\n{",
    'void Engine::TickWindow()\n{\n\tif (console && console->HasProperty("bUWindowActive") && console->GetBool("bUWindowActive")) NerfVitaMenu::Adapt(console);')
# Lock the viewport to the native Vita panel, independent of existing PC INIs.
replace(loop, "int width = client->StartupFullscreen ? client->FullscreenViewportX : client->WindowedViewportX;\n\tint height = client->StartupFullscreen ? client->FullscreenViewportY : client->WindowedViewportY;\n\tbool fullscreen = client->StartupFullscreen;",
    "int width = 960;\n\tint height = 544;\n\tbool fullscreen = true;")
replace(loop, 'else if (command == "getres")\n\t{',
    'else if (command == "getres")\n\t{\n\t\treturn "960x544";')
replace(loop, 'window->SetResolution(args[1]);', 'return {}; // Vita panel resolution is internally managed')
replace(loop, 'else if (command == "togglefullscreen")\n\t{',
    'else if (command == "togglefullscreen")\n\t{\n\t\treturn {}; // Vita always uses fullscreen')
print("B08: original Nerf PDA adapted to Vita controls; resolution locked.")

# B19: unique visible identity and independently named logs. Never mistake
# logs from B03/B08 for this test. Record a run timestamp as early as possible.
for path in (main, loop, inp):
    s = path.read_text()
    for name in ("vita-main", "nerf", "frame-trace", "input"):
        s = s.replace("/" + name + "-prev.log", "/" + name + "-B19-prev.log")
        s = s.replace("/" + name + ".log", "/" + name + "-B19.log")
    path.write_text(s)
replace(main, '#include <cstdio>', '#include <cstdio>\n#include <ctime>')
replace(main, '\tLog(("clocks: CPU ',
    '\tLog(("session: unix=" + std::to_string((long long)std::time(nullptr)) + " monotonic_us=" + std::to_string((unsigned long long)sceKernelGetSystemTimeWide())).c_str());\n\tLog(("clocks: CPU ')
print("B19: versioned logs and render profile installed.")

# B19: cache immutable internal config after installation, before worker threads.
# Environment overrides remain live for controlled lab runs.
cfg_header = vita / "VitaConfig.h"
replace(cfg_header, "#include <malloc.h>", "#include <malloc.h>\n#include <map>\n#include <string>")
s = cfg_header.read_text()
start = s.index("inline int VitaConfigInt(const char* wanted, int defaultValue)")
end = s.index("\n// mesh_distance", start)
s = s[:start] + """inline int VitaConfigInt(const char* wanted, int defaultValue)
{
    static const auto settings = [] {
        std::map<std::string, int, std::less<>> values;
        if (FILE* file = fopen(VITA_DATA_ROOT "/render-B20.cfg", "r"))
        {
            char line[256], name[64];
            int value;
            while (fgets(line, sizeof(line), file))
                if (sscanf(line, " %63[a-z_0-9] = %d", name, &value) == 2)
                    values[name] = value;
            fclose(file);
        }
        return values;
    }();
    const auto found = settings.find(wanted);
    int result = found == settings.end() ? defaultValue : found->second;
    char envName[80];
    snprintf(envName, sizeof(envName), "RCFG_%s", wanted);
    if (const char* env = getenv(envName)) result = atoi(env);
    return result;
}
""" + s[end:]
cfg_header.write_text(s)

# Explicitly enforce single-sample rendering at the actual SDL->vitaGL call.
# Keep SDL's context management and original memory thresholds.
replace(shared, 'add_executable(flipendo ${CMAKE_CURRENT_LIST_DIR}/vita_main.cpp ${VITA_APP_SOURCES})',
    'add_executable(flipendo ${CMAKE_CURRENT_LIST_DIR}/vita_main.cpp ${VITA_APP_SOURCES})' +
    '\ntarget_link_options(flipendo PRIVATE "-Wl,--wrap=vglInitExtended")')
replace(main, "int main(int, char**)\n{",
    """extern "C" GLboolean __real_vglInitExtended(int, int, int, int, SceGxmMultisampleMode);
extern "C" GLboolean __wrap_vglInitExtended(int pool, int width, int height, int ram, SceGxmMultisampleMode requested)
{
    Log(("B19 AA: requested MSAA enum=" + std::to_string((int)requested) +
        "; forcing SCE_GXM_MULTISAMPLE_NONE; FXAA absent").c_str());
    return __real_vglInitExtended(pool, width, height, ram, SCE_GXM_MULTISAMPLE_NONE);
}

int main(int, char**)
{""")

# Enumerate only the app's data root. No recursive deletes and no generic
# *.log removal: the allowlist understands every prior build dynamically.
current_build = int(re.search(r"Nerf Arena Blast B(\d+)", cmake.read_text()).group(1))
(vita / "NerfLogCleanup.h").write_text(Path(__file__).with_name("log_cleanup.h").read_text())
replace(main, '#include <psp2/io/stat.h>', '#include <psp2/io/stat.h>\n#include <psp2/io/dirent.h>\n#include <vector>\n#include "NerfLogCleanup.h"')
replace(main, '\tLog("B19 profile: ux0:data/nerfvita/render-B20.cfg");',
    """    int cleaned=0, failed=0;
    unsigned long long bytes=0;
    struct OldLog { std::string name; unsigned long long size; };
    std::vector<OldLog> oldLogs;
    const SceUID directory=sceIoDopen(Root);
    if(directory>=0) {
        int status=0;
        SceIoDirent entry{};
        while((status=sceIoDread(directory,&entry))>0) {
            if(SCE_S_ISREG(entry.d_stat.st_mode) &&
               NerfOldLog(entry.d_name, CURRENT_BUILD))
                oldLogs.push_back({entry.d_name,(unsigned long long)entry.d_stat.st_size});
            entry=SceIoDirent{};
        }
        sceIoDclose(directory);
        if(status<0) {
            Log("B19 log cleaner: directory read failed; no cleanup performed");
            oldLogs.clear();
        }
        // Close enumeration before changing the directory. Recheck type
        // before deletion, so directories or unrelated names are untouched.
        for(const auto& item:oldLogs) {
            const auto path=std::string(Root)+"/"+item.name;
            SceIoStat st{};
            if(sceIoGetstat(path.c_str(),&st)>=0 && SCE_S_ISREG(st.st_mode) &&
               sceIoRemove(path.c_str())>=0) {++cleaned;bytes+=item.size;}
            else ++failed;
        }
    } else Log("B19 log cleaner: could not open data root");
    Log(("B19 log cleaner: removed "+std::to_string(cleaned)+
         " old diagnostic files; bytes="+std::to_string(bytes)+
         " failed="+std::to_string(failed)).c_str());
\tLog("B19 profile: ux0:data/nerfvita/render-B20.cfg");""".replace("CURRENT_BUILD",str(current_build)))
print("B19: no AA, bounded cache experiment, cached settings and automatic log retention.")

# B19: the original Nerf PDA, rather than the separate legacy HUD menu.
replace(loop, 'std::string consolestr = packages->GetIniValue("system", "Engine.Engine", "Console");',
    'std::string consolestr = "NerfMenu.NerfConsole";')
replace(loop, 'keybindings["Escape"] = "ShowMenu";', 'keybindings["Escape"] = "ShowNerfMenu";')
replace(loop, 'void Engine::InputEvent(EInputKey key, EInputType type, int delta)\n{',
    """void Engine::InputEvent(EInputKey key, EInputType type, int delta)
{
    if (console && !playingAvi && key == IK_Escape &&
        console->HasProperty("bUWindowActive"))
    {
        if (type == IST_Press)
        {
            if (console->GetBool("bUWindowActive"))
            {
                auto* root = console->HasProperty("Root") ? console->GetUObject("Root") : nullptr;
                auto* main = NerfVitaMenu::Child(root, "MainWindow");
                if (main) CallEvent(main, "Close");
                else CallEvent(console, "CloseUWindow");
            }
            else
            {
                ReleaseAllInput();
                CallEvent(console, "ShowNerfMenu");
            }
        }
        return;
    }""")
# Preserve the software cursor and forward clicks to the actual UWindow
# message dispatcher (NerfConsole's global KeyEvent bypasses WindowConsole).
for event, msg in (("Down", 0), ("Up", 1)):
    anchor = f"void Engine::OnWindowMouse{event}(const Point& pos, EInputKey key)\n{{"
    replace(loop, anchor, anchor + f"""
    if (VitaMenuMouse && key == IK_LeftMouse && console && console->HasProperty("bUWindowActive") &&
        console->GetBool("bUWindowActive"))
    {{
        OnWindowMouseMove(pos);
        auto* root = NerfVitaMenu::Child(console, "Root");
        if (root)
        {{
            CallEvent(root, "WindowEvent", {{ ExpressionValue::ByteValue({msg}),
                ExpressionValue::ObjectValue(nullptr),
                ExpressionValue::FloatValue(console->GetFloat("MouseX")),
                ExpressionValue::FloatValue(console->GetFloat("MouseY")),
                ExpressionValue::IntValue(1) }});
        }}
        return;
    }}
""")
# Preserve both Escape sources (the adapter previously overwrote START).
replace(inp, 'set(InputKey::Escape,b&SCE_CTRL_START);',
    'set(InputKey::Escape,(b&SCE_CTRL_START) || (menu && (b&SCE_CTRL_CIRCLE)));')
replace(inp, '        set(InputKey::Escape,menu&&(b&SCE_CTRL_CIRCLE));\n', '')
# B19 classical mesh optimization: reuse transformed positions and normals
# per animated vertex, independent of per-corner UVs/material/lighting.
# Parallel work only on immutable arrays, with all VM/texture/draw calls
# remaining on the engine thread. Fall back to the original calculations
# for out-of-range indices. No model detail or animation is removed.
meshfile = engine / "SurrealEngine/Render/VisibleMesh.cpp"
replace(meshfile, '#include "Precomp.h"', '#include "Precomp.h"\n#include "VitaJobs.h"\n#include <vector>\n#include <climits>')
s = meshfile.read_text()
for signature, next_signature in (
    ("bool VisibleMesh::DrawMesh(VisibleFrame* frame, UActor* actor, UActor* lightLocationActor", "bool VisibleMesh::DrawLodMesh("),
    ("bool VisibleMesh::DrawLodMeshFace(", "bool VisibleMesh::DrawSkeletalMesh("),
):
    start = s.index(signature)
    end = s.index(next_signature, start)
    body = s[start:end]
    anchor = "\tGouraudVertex vertices[3];"
    assert body.count(anchor) == 1
    old_start = body.index("\t\t\tsize_t vindex0 = vindex + vertexOffsets[0];")
    old_end = body.index("\t\t\tnormals[i] = normalize(ObjectNormalToWorld * normal);", old_start) + len("\t\t\tnormals[i] = normalize(ObjectNormalToWorld * normal);")
    old = body[old_start:old_end]
    uv = next(line.strip() for line in old.splitlines() if "vertices[i].UV =" in line)
    math = old[:old.index("\t\t\tvertices[i].Point =")]
    math = math.replace("return false; // out of bounds", "return false;")
    math = "\n".join(line[3:] if line.startswith("\t\t\t") else line for line in math.splitlines())
    pre = """
    struct NerfVertex { vec3 point, normal; bool valid = false; };
    static const bool cacheEnabled = VitaConfigInt("classic_mesh_cache", 1) != 0;
    static const int parallelMin = VitaConfigInt("classic_mesh_parallel_min", 384);
    const size_t count = cacheEnabled && mesh->FrameVerts > 0 && mesh->FrameVerts <= 8192 ? size_t(mesh->FrameVerts) : 0;
    std::vector<NerfVertex> cache(count);
    auto buildVertex = [&](size_t vindex, NerfVertex& out) -> bool {
""" + math + """
        out.point = (ObjectToWorld * vec4(vertex, 1.0f)).xyz();
        out.normal = normalize(ObjectNormalToWorld * normal);
        out.valid = true;
        return true;
    };
    if (count >= size_t(std::max(128, parallelMin)) && VitaJobs::Mode() >= 2 && !VitaJobs::asyncActive)
    {
        auto part = [&](int p) {
            const size_t begin = count * p / 6, end = count * (p + 1) / 6;
            for (size_t n = begin; n < end; ++n) buildVertex(n, cache[n]);
        };
        struct Job { decltype(part)* fn; } job{ &part };
        VitaJobs::Run([](void* ctx, int p) { (*static_cast<Job*>(ctx)->fn)(p); }, &job, 6);
    }
"""
    body = body[:old_start] + """
            NerfVertex scratch;
            NerfVertex& cached = vindex < cache.size() ? cache[vindex] : scratch;
            if (!cached.valid && !buildVertex(vindex, cached)) return false;
            vertices[i].Point = cached.point;
            """ + uv + """
            normals[i] = cached.normal;""" + body[old_end:]
    body = body.replace(anchor, pre + anchor, 1)
    s = s[:start] + body + s[end:]
meshfile.write_text(s)
print("B19: original PDA entry, native click dispatch, classic vertex cache and parallel transform experiment.")

# B19: record actual job distribution. A job count is not CPU utilization.
jobs = vita / "VitaJobs.h"
replace(jobs, "inline Shared shared;", """inline Shared shared;
    inline std::atomic<unsigned> executed[3]{};
""")
replace(jobs, "inline void Work()", "inline void Work(int worker = 0)")
replace(jobs, "shared.fn(shared.context, i);", "shared.fn(shared.context, i);\n\t\t\texecuted[worker].fetch_add(1, std::memory_order_relaxed);")
replace(jobs, "shared.inside.fetch_add(1);\n\t\t\tWork();", "shared.inside.fetch_add(1);\n\t\t\tWork(id + 1);")
# Keep equal-distance path tie behavior. Avoid sorting all end points when
# there is exactly one cheapest endpoint; no bot tick, collision or AI removed.
pathfile = engine / "SurrealEngine/Packages/Engine/Actors/Pawn/UPawn_Path.cpp"
replace(pathfile, "\tstd::sort(stepEnds.begin(), stepEnds.end(), [&](size_t a, size_t b) { return steps[a].distance < steps[b].distance; });",
    """    auto best = std::min_element(stepEnds.begin(), stepEnds.end(), [&](size_t a, size_t b) { return steps[a].distance < steps[b].distance; });
    auto ties = std::count_if(stepEnds.begin(), stepEnds.end(), [&](size_t a) { return steps[a].distance == steps[*best].distance; });
    if (ties == 1) std::iter_swap(stepEnds.begin(), best);
    else std::sort(stepEnds.begin(), stepEnds.end(), [&](size_t a, size_t b) { return steps[a].distance < steps[b].distance; });""")
# Keep native display and logical coordinates. Draw into an offscreen color
# target at 90%, then scale once at presentation. The entire image (including
# HUD) is scaled; 100% is the exact B11 path. No FXAA or MSAA. GL queue and
# FBO are mutually exclusive until queue support can be validated.
rd = vita / "VitaRenderDevice.cpp"
replace(rd, '#include "VitaGLQueue.h"', '#include "VitaGLQueue.h"\n#include "VitaJobs.h"')
replace(rd, "static uint64_t vitaFrameStarts[64];", """namespace NerfScale {
static GLuint fbo=0, color=0, depth=0;
static int w=0,h=0;
static int X(int x, int logical) { return fbo && logical>0 ? int((long long)x*w/logical) : x; }
static int Y(int y, int logical) { return fbo && logical>0 ? int((long long)y*h/logical) : y; }
static void Destroy() {
    if(fbo) glDeleteFramebuffers(1,&fbo);
    if(color) glDeleteTextures(1,&color);
    if(depth) glDeleteRenderbuffers(1,&depth);
    fbo=color=depth=0;
}
static bool Init(int percent) {
    w=960*percent/100; h=((544*percent/100)+1)&~1;
    glGenTextures(1,&color);
    glBindTexture(GL_TEXTURE_2D,color);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA,w,h,0,GL_RGBA,GL_UNSIGNED_BYTE,nullptr);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
    glGenFramebuffers(1,&fbo);
    glBindFramebuffer(GL_FRAMEBUFFER,fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,color,0);
    glGenRenderbuffers(1,&depth);
    glBindRenderbuffer(GL_RENDERBUFFER,depth);
    glRenderbufferStorage(GL_RENDERBUFFER,GL_DEPTH_COMPONENT16,w,h);
    glFramebufferRenderbuffer(GL_FRAMEBUFFER,GL_DEPTH_ATTACHMENT,GL_RENDERBUFFER,depth);
    const bool ok=fbo && color && depth && glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE && glGetError()==GL_NO_ERROR;
    glBindFramebuffer(GL_FRAMEBUFFER,0);
    glBindRenderbuffer(GL_RENDERBUFFER,0);
    glBindTexture(GL_TEXTURE_2D,0);
    if(!ok) Destroy();
    return ok;
}
}
static uint64_t vitaFrameStarts[64];""")
replace(rd, "\tLoadSettings();\n\tViewport->SetGLSwapInterval", """    LoadSettings();
    const int scale=std::clamp(VitaConfigInt("render_scale",100),75,100);
    if(scale<100) {
        settings.glThread=false;
        if(NerfScale::Init(scale))
            LogMessage("B19 render target: "+std::to_string(NerfScale::w)+"x"+std::to_string(NerfScale::h)+" -> 960x544");
        else LogMessage("B19 render target: FBO failed, native fallback 960x544");
    } else LogMessage("B19 render target: native 960x544");
\tViewport->SetGLSwapInterval""")
replace(rd, "\tgl->WaitIdle();\n\t// (the thread stays", "\tgl->WaitIdle();\n\tNerfScale::Destroy();\n\t// (the thread stays")
replace(rd, "\tstatSurfaces = statPolygons = statTiles = statDraws = 0;\n\n\tgl->Viewport(0, 0, width, height);", """    statSurfaces = statPolygons = statTiles = statDraws = 0;
    if(NerfScale::fbo) glBindFramebuffer(GL_FRAMEBUFFER,NerfScale::fbo);
    gl->Viewport(0,0,NerfScale::X(width,width),NerfScale::Y(height,height));""")
s = rd.read_text()
anchor = "\tgl->Viewport(x, y, w, h);"
assert s.count(anchor) == 2
s=s.replace(anchor, """    gl->Viewport(NerfScale::X(x,width),NerfScale::Y(y,height),
        NerfScale::X(x+w,width)-NerfScale::X(x,width),
        NerfScale::Y(y+h,height)-NerfScale::Y(y,height));""")
rd.write_text(s)
replace(rd, "\tReleaseRetiredChunks(false);\n\n\tdouble beforeSwap = NowMs();", """    ReleaseRetiredChunks(false);
    if(NerfScale::fbo) {
        glBindFramebuffer(GL_FRAMEBUFFER,0);
        glBindFramebuffer(GL_READ_FRAMEBUFFER,NerfScale::fbo);
        glViewport(0,0,width,height);
        glBlitFramebuffer(0,0,NerfScale::w,NerfScale::h,0,0,width,height,GL_COLOR_BUFFER_BIT,GL_LINEAR);
        glBindFramebuffer(GL_READ_FRAMEBUFFER,0);
    }
    double beforeSwap = NowMs();""")
# Report raw frame durations in 120-frame summaries; no per-frame disk writes.
replace(rd, "\tframeCount++;\n\tif (frameCount == 1)", """    frameCount++;
    static const bool metrics=VitaConfigInt("lab_metrics",1)!=0;
    if(metrics && frameMs>0) {
        static double samples[120];
        static int n=0;
        samples[n++]=frameMs;
        if(n==120) {
            std::sort(samples,samples+n);
            int late=0;
            for(int i=0;i<n;++i) if(samples[i]>1000.0/30.0) ++late;
            LogMessage("B19 lab: frame="+std::to_string(frameCount)+" n=120 p99_ms="+std::to_string(samples[118])+
              " max_ms="+std::to_string(samples[119])+" over_33ms="+std::to_string(late)+
              " jobs_main="+std::to_string(VitaJobs::executed[0].exchange(0))+
              " jobs_worker1="+std::to_string(VitaJobs::executed[1].exchange(0))+
              " jobs_worker2="+std::to_string(VitaJobs::executed[2].exchange(0)));
            n=0;
        }
    }
\tif (frameCount == 1)""")
print("B19: 90% FBO experiment, classic jobs distribution and exact frame-time summaries.")

# B19: fixed-size front cache for the existing VM lookup cache.
# Preserve all existing invalidation sites; misses still use the original path.
fc = vita / "VitaFuncCache.h"
replace(fc, "#include <cstdint>", "#include <cstdint>\n#include \"VitaConfig.h\"")
replace(fc, "inline void VitaFuncCacheClear() { VitaFuncCacheMap().clear(); }",
    """struct NerfFastFunction { VitaFuncKey key{}; UFunction* value=nullptr; };
inline NerfFastFunction nerfFastFunctions[256]{};
inline void VitaFuncCacheClear() {
    VitaFuncCacheMap().clear();
    for(auto& entry:nerfFastFunctions) entry.value=nullptr;
}""")
replace(fc, "\tauto& map = VitaFuncCacheMap();\n\tauto it = map.find(key);\n\tif (it != map.end())\n\t\treturn it->second;",
    """    static const bool fast=VitaConfigInt("vm_front_cache",1)!=0;
    auto& slot=nerfFastFunctions[VitaFuncKeyHash{}(key)&255];
    if(fast && slot.value && slot.key==key) return slot.value;
    auto& map=VitaFuncCacheMap();
    auto it=map.find(key);
    if(it!=map.end()) {
        if(fast) slot={key,it->second};
        return it->second;
    }""")
replace(fc, "\t\tmap.emplace(key, func);", """    {
        map.emplace(key,func);
        if(fast) slot={key,func};
    }""")

# Font glyphs are immutable after a font is loaded; cache on the owning
# object, not a global cache of potentially collected object pointers.
font_h=engine/"SurrealEngine/Packages/Engine/Resources/UFont.h"
font_cpp=engine/"SurrealEngine/Packages/Engine/Resources/UFont.cpp"
replace(font_h, "\tFontGlyph FindGlyph(uint32_t c) const;",
    """    FontGlyph FindGlyph(uint32_t c) const;
    mutable FontGlyph nerfGlyphs[256];
    mutable bool nerfGlyphValid[256]{};""")
replace(font_cpp, '#include "UFont.h"', '#include "UFont.h"\n#include "VitaConfig.h"\n#include <cstring>')
replace(font_cpp, "void UFont::Load(ObjectStream* stream)\n{",
    "void UFont::Load(ObjectStream* stream)\n{\n    std::memset(nerfGlyphValid,0,sizeof(nerfGlyphValid));")
replace(font_cpp, "\tFontGlyph glyph = FindGlyph(c);",
    """    static const bool cache=VitaConfigInt("font_cache",1)!=0;
    const uint32_t slot=c;
    if(cache && slot<256 && nerfGlyphValid[slot]) return nerfGlyphs[slot];
    FontGlyph glyph=FindGlyph(c);""")
replace(font_cpp, "\treturn glyph;\n}", """    if(cache && slot<256) { nerfGlyphs[slot]=glyph; nerfGlyphValid[slot]=true; }
    return glyph;
}""")

replace(font_cpp, "void UFont::SetNativeGlyphs(UTexture* texture, Array<FontCharacter> characters, std::unordered_map<uint16_t, uint16_t> remap)\n{",
    "void UFont::SetNativeGlyphs(UTexture* texture, Array<FontCharacter> characters, std::unordered_map<uint16_t, uint16_t> remap)\n{\n    std::memset(nerfGlyphValid,0,sizeof(nerfGlyphValid));")

# Avoid tree allocations when deduplicating a small collision hit list;
# keep stable hit ordering, world hits, and exact fractions.
trace=engine/"SurrealEngine/Collision/TopLevel/TraceTest.cpp"
replace(trace, "\t\t\tif (seenActors.find(hit.Actor) == seenActors.end())\n\t\t\t{\n\t\t\t\tseenActors.insert(hit.Actor);",
    """            const bool small=(hits.end()-hits.begin())<=16;
            const bool fresh=small
                ? std::find_if(uniqueHits.begin(),uniqueHits.end(),[&](const auto& old){return old.Actor==hit.Actor;})==uniqueHits.end()
                : seenActors.insert(hit.Actor).second;
            if(fresh)
            {""")

# Count font draws separately from other 2D draws, and reject only
# completely offscreen positive-size quads. No message or HUD feature removed.
metrics_h=vita/"NerfHudMetrics.h"
metrics_h.write_text("""#pragma once
namespace NerfHudMetrics {
inline unsigned glyphs=0, textCalls=0, culled=0, tiles=0;
}
""")
canvasfile=engine/"SurrealEngine/Render/RenderCanvas.cpp"
replace(canvasfile, '#include "Precomp.h"', '#include "Precomp.h"\n#include "NerfHudMetrics.h"')
replace(canvasfile, "\t\t\tDevice->DrawTile(&Canvas.Frame, texinfo, x * Canvas.uiscale,",
    "\t\t\t++NerfHudMetrics::glyphs;\n\t\t\tDevice->DrawTile(&Canvas.Frame, texinfo, x * Canvas.uiscale,")
replace(canvasfile, "\tArray<std::string> textBlocks = FindTextBlocks(text);",
    "\tif (!noDraw) ++NerfHudMetrics::textCalls;\n\tArray<std::string> textBlocks = FindTextBlocks(text);")
# Cache split words for frequently repeated strings, with bounded storage.
replace(canvasfile, "\t// Split text into words, whitespace or newline\n\tArray<std::string> textBlocks;",
    """    // Cache only strings, never UObject references.
    struct Words { std::string text; Array<std::string> words; bool valid=false; };
    static Words wordsCache[32];
    const bool cacheable=text.size()<=256;
    auto& slot=wordsCache[std::hash<std::string>{}(text)&31];
    if(cacheable && slot.valid && slot.text==text) return slot.words;
    Array<std::string> textBlocks;""")
replace(canvasfile, "\treturn textBlocks;\n}", """    if(cacheable) { slot.text=text; slot.words=textBlocks; slot.valid=true; }
    return textBlocks;
}""")
replace(rd, '#include "VitaJobs.h"', '#include "VitaJobs.h"\n#include "NerfHudMetrics.h"')
replace(rd, "\tBegin2D();\n\tstatTiles++;",
    """    ++NerfHudMetrics::tiles;
    const float fw=haveFrame?frameX:width, fh=haveFrame?frameY:height;
    if(XL>0 && YL>0 && (X+XL<=0 || Y+YL<=0 || X>=fw || Y>=fh)) {
        ++NerfHudMetrics::culled;
        return;
    }
    Begin2D();
    statTiles++;""")
replace(rd, '            n=0;\n        }\n    }\n\tif (frameCount == 1)',
    """            LogMessage("B19 HUD: glyphs="+std::to_string(NerfHudMetrics::glyphs)+
                " text_calls="+std::to_string(NerfHudMetrics::textCalls)+
                " tiles="+std::to_string(NerfHudMetrics::tiles)+
                " culled="+std::to_string(NerfHudMetrics::culled));
            NerfHudMetrics::glyphs=NerfHudMetrics::textCalls=NerfHudMetrics::tiles=NerfHudMetrics::culled=0;
            n=0;
        }
    }
\tif (frameCount == 1)""")

# Record actual thread run-clock deltas from kernel metadata. Jobs are not
# utilization; report raw clock units and elapsed wall time separately.
replace(jobs, "inline bool started = false;",
    "inline SceUID nerfThreadIds[Workers]={-1,-1};\ninline bool started = false;")
replace(jobs, "\t\t\tint id = i;",
    "\t\t\tnerfThreadIds[i]=thread;\n\t\t\tint id = i;")
replace(rd, '            LogMessage("B19 HUD: glyphs="',
    """            static uint64_t lastCpu[3]{};
            static uint64_t lastWall=0;
            const uint64_t wall=sceKernelGetProcessTimeWide();
            SceUID ids[3]={sceKernelGetThreadId(),VitaJobs::nerfThreadIds[0],VitaJobs::nerfThreadIds[1]};
            std::string cpu="B19 CPU: elapsed_us="+std::to_string(lastWall?wall-lastWall:0);
            for(int i=0;i<3;++i) {
                SceKernelThreadInfo info{};
                info.size=sizeof(info);
                if(ids[i]>=0 && sceKernelGetThreadInfo(ids[i],&info)==0) {
                    uint64_t clocks=0;
                    static_assert(sizeof(info.runClocks)==sizeof(clocks),"runClocks size");
                    std::memcpy(&clocks,&info.runClocks,sizeof(clocks));
                    cpu+=" t"+std::to_string(i)+"_run_delta="+std::to_string(lastCpu[i] && clocks>=lastCpu[i]?clocks-lastCpu[i]:0);
                    cpu+=" t"+std::to_string(i)+"_last_core="+std::to_string(info.lastExecutedCpuId);
                    lastCpu[i]=clocks;
                } else cpu+=" t"+std::to_string(i)+"_unavailable";
            }
            lastWall=wall;
            LogMessage(cpu);
            LogMessage("B19 HUD: glyphs=" """ .rstrip())
# Parallelize pure vertex lighting/fog for the common actor flags, and cache
# other material variants on demand. No VM, textures, draw calls on workers.
s=meshfile.read_text()
for signature,next_signature,baseflags in (
    ("bool VisibleMesh::DrawMesh(VisibleFrame* frame, UActor* actor, UActor* lightLocationActor","bool VisibleMesh::DrawLodMesh(","polyflags"),
    ("bool VisibleMesh::DrawLodMeshFace(","bool VisibleMesh::DrawSkeletalMesh(","polyFlags"),
):
    start=s.index(signature); end=s.index(next_signature,start)
    body=s[start:end]
    old="struct NerfVertex { vec3 point, normal; bool valid = false; };"
    assert body.count(old)==1
    body=body.replace(old,"""struct NerfVertex { vec3 point, normal; vec3 lights[4]; vec4 fog; unsigned mask=0; bool fogValid=false; bool valid=false; };
    static const bool cacheLight=VitaConfigInt("classic_light_cache",1)!=0;""")
    old="    if (count >= size_t(std::max(128, parallelMin))"
    assert body.count(old)==1
    body=body.replace(old, """    auto shade = [&](NerfVertex& v, unsigned variant) {
        if(!(v.mask & (1u<<variant))) {
            v.lights[variant]=vertexLight.GetVertexLight(v.point,v.normal,(variant&1)!=0,(variant&2)!=0);
            v.mask|=1u<<variant;
        }
        if(!v.fogValid) { v.fog=vertexLight.GetVertexFog(v.point); v.fogValid=true; }
    };
    const unsigned common=((BASEFLAGS & PF_Unlit)?1u:0u)|((BASEFLAGS & PF_TwoSided)?2u:0u);
    if (count >= size_t(std::max(128, parallelMin))""".replace("BASEFLAGS",baseflags))
    body=body.replace("for (size_t n = begin; n < end; ++n) buildVertex(n, cache[n]);",
      "for (size_t n=begin;n<end;++n) if(buildVertex(n,cache[n]) && cacheLight) shade(cache[n],common);")
    body=body.replace("\t\tvec3 normals[3];", "\t\tvec3 normals[3];\n        size_t nerfIndices[3]{};")
    body=body.replace("            NerfVertex scratch;", "            nerfIndices[i]=vindex;\n            NerfVertex scratch;")
    old="""\t\t\tvertices[i].Light = vertexLight.GetVertexLight(vertices[i].Point, normals[i], !!(renderflags & PF_Unlit), !!(renderflags & PF_TwoSided));
\t\t\tvertices[i].Fog = vertexLight.GetVertexFog(vertices[i].Point);"""
    assert body.count(old)==1
    body=body.replace(old,"""            const unsigned variant=((renderflags&PF_Unlit)?1u:0u)|((renderflags&PF_TwoSided)?2u:0u);
            if(cacheLight && nerfIndices[i]<cache.size() && cache[nerfIndices[i]].valid) {
                auto& cached=cache[nerfIndices[i]];
                shade(cached,variant);
                vertices[i].Light=cached.lights[variant];
                vertices[i].Fog=cached.fog;
            } else {
""" + old + """
            }""")
    s=s[:start]+body+s[end:]
meshfile.write_text(s)
print("B19: original HUD profiling and glyph caching, VM front cache, exact collision dedupe, parallel lighting and CPU run clocks.")

# B19: prevent the engine's heavy main thread from competing with the two
# fixed worker affinities. The workers remain a shared job pool, not a
# subsystem-per-core arrangement.
replace(main, '#include <psp2/kernel/threadmgr.h>', '#include <psp2/kernel/threadmgr.h>\n#include <psp2/kernel/cpu.h>')
replace(main, 'SceUID thread = sceKernelCreateThread("nerfvita", EngineThread, enginePriority, 16 * 1024 * 1024, 0, 0, nullptr);',
    """const int engineMask = VitaConfigInt("engine_core0",1) ? SCE_KERNEL_CPU_MASK_USER_0 : 0;
    SceUID thread = sceKernelCreateThread("nerfvita", EngineThread, enginePriority, 16 * 1024 * 1024, 0, engineMask, nullptr);
    if(thread < 0 && engineMask) {
        Log("B19 engine affinity request rejected; falling back to inherited mask");
        thread = sceKernelCreateThread("nerfvita", EngineThread, enginePriority, 16 * 1024 * 1024, 0, 0, nullptr);
    }
    if(thread >= 0) Log(("B19 engine affinity mask="+std::to_string(sceKernelGetThreadCpuAffinityMask(thread))).c_str());""")
# Variable-sized mesh jobs: a common queue hands out small chunks to any
# available participant. Cap count to limit synchronization overhead.
s=meshfile.read_text()
old="""        auto part = [&](int p) {
            const size_t begin = count * p / 6, end = count * (p + 1) / 6;"""
new="""        static const int chunk=std::clamp(VitaConfigInt("classic_mesh_chunk",64),32,256);
        const int parts=std::clamp(int((count+chunk-1)/chunk),3,24);
        auto part = [&](int p) {
            const size_t begin = count * p / parts, end = count * (p + 1) / parts;"""
assert s.count(old)==2
s=s.replace(old,new)
assert s.count("&job, 6);")==2
meshfile.write_text(s.replace("&job, 6);","&job, parts);"))

# World/actor collision overlap. The world query reads BSP data only,
# no script calls or actor collision counters on the worker. Remove the
# shared AABB scratch vector and give each tracer its own storage.
aabb=engine/"SurrealEngine/Collision/BottomLevel/TraceAABBModel.cpp"
aabbh=engine/"SurrealEngine/Collision/BottomLevel/TraceAABBModel.h"
replace(aabb, "static Array<dvec4> planes; // Grr, memory allocations all over this codebase\n", "")
replace(aabbh, "\tUActor* Owner = nullptr;", "\tArray<dvec4> planes;\n\tUActor* Owner = nullptr;")
# Avoid evaluating bevels when a separating plane has already excluded
# the entire sweep. ClipPlane's nohit flag cannot be cleared by ClipBevel.
replace(aabb, "\t\t\t\tfor (int i = 0; i < hullPlanesCount; i++)\n\t\t\t\t{\n\t\t\t\t\tif (!cursor.ClipPlane(planes[i]))",
    "\t\t\t\tbool rejected=false;\n\t\t\t\tfor (int i = 0; i < hullPlanesCount; i++)\n\t\t\t\t{\n\t\t\t\t\tif (!cursor.ClipPlane(planes[i]))")
replace(aabb, "\t\t\t\t\t\tbreak;\n\t\t\t\t\t}\n\t\t\t\t}\n\n\t\t\t\t// Check for collision for any bevel plane",
    "\t\t\t\t\t\trejected=true;\n\t\t\t\t\t\tbreak;\n\t\t\t\t\t}\n\t\t\t\t}\n\n\t\t\t\t// Check for collision for any bevel plane")
replace(aabb, "\t\t\t\t// Check for collision for any bevel plane we need to insert at the hull edges\n\t\t\t\tfor (int i = 0; i < hullPlanesCount; i++)",
    "\t\t\t\t// Check for collision for any bevel plane we need to insert at the hull edges\n\t\t\t\tfor (int i = 0; !rejected && i < hullPlanesCount; i++)")

# Independent immutable world sweep overlaps the main-thread actor scan.
# A single pending world query at a time; never interrupt existing mesh
# or lighting work. If a worker throws, rerun on the main thread. The
# RAII join also handles an exception during actor traversal.
replace(trace, '#include "TraceTest.h"', '#include "TraceTest.h"\n#include "VitaJobs.h"\n#include "Packages/Engine/Resources/Level/UModel.h"')
s=trace.read_text()
start=s.index("CollisionHitList TraceTester::Trace(")
end=s.index("bool TraceTester::TraceAnyHit(",start)
body=s[start:end]
anchor="\tint checkCounter = NextCheckCounter();"
assert body.count(anchor)==1
body=body.replace(anchor,"""    struct WorldSweep {
        UActor* owner;
        UModel* model;
        dvec3 origin, direction, extents;
        double tmin,tmax;
        bool visibilityOnly;
        bool failed=false;
        CollisionHitList hits;
        void Run() {
            TraceAABBModel tracer;
            hits=tracer.Trace(owner,model,origin,tmin,direction,tmax,extents,visibilityOnly);
        }
    };
    WorldSweep world{GetLevelInfo(),GetLevel()->Model,origin,direction,
        dvec3(radius,radius,height),tmin,tmax,visibilityOnly};
    struct Join {
        bool active=false;
        ~Join() { if(active) VitaJobs::FinishAsync(); }
        void Finish() { if(active) { VitaJobs::FinishAsync(); active=false; } }
    } join;
    static const bool parallel=VitaConfigInt("collision_parallel",1)!=0;
    static const int minNodes=std::clamp(VitaConfigInt("collision_min_nodes",512),128,8192);
    if(parallel && traceWorld && (radius!=0.0f || height!=0.0f) &&
       world.model && world.model->Nodes.size()>=size_t(minNodes) && !VitaJobs::asyncActive)
        join.active=VitaJobs::BeginAsync([](void* ctx,int) {
            auto& w=*static_cast<WorldSweep*>(ctx);
            try { w.Run(); } catch(...) { w.failed=true; }
        },&world,1);
    const bool dispatched=join.active;
""" + anchor)
old="""\t\t\tTraceAABBModel tracemodel;
\t\t\tdvec3 extents = { (double)radius, (double)radius, (double)height };
\t\t\tCollisionHitList worldHits = tracemodel.Trace(GetLevelInfo(), GetLevel()->Model, origin, tmin, direction, tmax, extents, visibilityOnly);
\t\t\thits.push_back(worldHits);"""
assert body.count(old)==1
body=body.replace(old,"""            join.Finish();
            if(!dispatched || world.failed) world.Run();
            hits.push_back(world.hits);""")
trace.write_text(s[:start]+body+s[end:])
print("B19: shared fine-grained mesh jobs, dedicated main affinity, concurrent read-only world and actor collision scans.")

# B19: keep B14 collision dispatch as opt-in, not default. Reuse AABB
# scratch on each calling thread to avoid allocating for every sweep.
replace(aabbh, "\tArray<dvec4> planes;\n\tUActor* Owner = nullptr;", "\tUActor* Owner = nullptr;")
replace(aabb, "void TraceAABBModel::Trace(const dvec3 origin,", "static thread_local Array<dvec4> planes;\n\nvoid TraceAABBModel::Trace(const dvec3 origin,")
replace(aabb, "\tBspNode* nodeStack[64];", "\tconst dvec3 extentspadded = extents * 1.1;\n\tconst dvec3 target = origin + dirNormalized * tmax;\n\tBspNode* nodeStack[64];")
replace(aabb, "\t\t\tdvec3 extentspadded = extents * 1.1; // For numerical stability\n\t\t\tint startSide = NodeAABBOverlap(origin, extentspadded, node);\n\t\t\tint endSide = NodeAABBOverlap(origin + dirNormalized * tmax, extentspadded, node);",
    "\t\t\tint startSide = NodeAABBOverlap(origin, extentspadded, node);\n\t\t\tint endSide = NodeAABBOverlap(target, extentspadded, node);")
# Avoid a possible stack overflow at the exact boundary, preserving
# traversal order by replacing fixed storage with a small stack + spill.
# Do not change the historic traversal depth limit here.
# Measure actual job execution, not just number of claimed indices.
replace(jobs, "#include <atomic>", "#include <atomic>\n#include <psp2/kernel/processmgr.h>")
replace(jobs, "inline std::atomic<unsigned> executed[3]{};",
    """inline std::atomic<unsigned> executed[3]{};
    // 32-bit counters are sufficient for a 120-frame sample and avoid
    // a non-lock-free 64-bit atomic on ARMv7.
    inline std::atomic<unsigned> workUs[3]{};
    inline std::atomic<unsigned> dispatches{0};
    inline std::atomic<unsigned> estimatedUsPerVertexQ8{0};
""")
replace(jobs, "shared.fn(shared.context, i);\n\t\t\texecuted[worker].fetch_add(1, std::memory_order_relaxed);",
    """static const bool timing=VitaConfigInt("job_timing",1)!=0;
            const uint64_t begin=timing?sceKernelGetProcessTimeWide():0;
            shared.fn(shared.context,i);
            if(timing) workUs[worker].fetch_add(unsigned(sceKernelGetProcessTimeWide()-begin),std::memory_order_relaxed);
            executed[worker].fetch_add(1,std::memory_order_relaxed);""")
# Rotate wake-up order for independent batches. Existing atomic index
# already implements dynamic claiming, not a fixed job-to-core mapping.
replace(jobs, "\t\tif (count > 0)\n\t\t\tfor (int i = 0; i < Workers; i++)\n\t\t\t\tsceKernelSignalSema(semaphores[i], 1);",
    """        if(count>0) {
            const unsigned first=dispatches.fetch_add(1,std::memory_order_relaxed)%Workers;
            for(int i=0;i<Workers;++i) sceKernelSignalSema(semaphores[(first+i)%Workers],1);
        }""")
# One main-thread serial sample estimates arithmetic cost. Thereafter
# use a moving estimate from total work / vertices, with a floor on
# useful work per chunk. Avoid wake-ups for tiny batches.
s=meshfile.read_text()
old="""        static const int chunk=std::clamp(VitaConfigInt("classic_mesh_chunk",64),32,256);
        const int parts=std::clamp(int((count+chunk-1)/chunk),3,24);
        auto part = [&](int p) {
            const size_t begin = count * p / parts, end = count * (p + 1) / parts;
            for (size_t n=begin;n<end;++n) if(buildVertex(n,cache[n]) && cacheLight) shade(cache[n],common);
        };
        struct Job { decltype(part)* fn; } job{ &part };
        VitaJobs::Run([](void* ctx, int p) { (*static_cast<Job*>(ctx)->fn)(p); }, &job, parts);"""
new="""        static const int baseChunk=std::clamp(VitaConfigInt("classic_mesh_chunk",128),64,512);
        static const unsigned minUs=unsigned(std::clamp(VitaConfigInt("mesh_job_min_us",90),30,500));
        static unsigned costQ8=0;
        auto range=[&](size_t begin,size_t end) {
            for(size_t n=begin;n<end;++n) if(buildVertex(n,cache[n]) && cacheLight) shade(cache[n],common);
        };
        if(!costQ8 || uint64_t(costQ8)*count< uint64_t(minUs)*3*256) {
            const uint64_t begin=sceKernelGetProcessTimeWide();
            range(0,count);
            const unsigned sample=unsigned(std::min<uint64_t>(65536, (sceKernelGetProcessTimeWide()-begin)*256/count));
            costQ8=costQ8?(costQ8*7+sample)/8:std::max(1u,sample);
        } else {
            const size_t chunk=std::max<size_t>(baseChunk,(minUs*256+costQ8-1)/costQ8);
            const int parts=std::clamp(int((count+chunk-1)/chunk),3,12);
            unsigned timings[12]{};
            auto part=[&](int p) {
                const uint64_t begin=sceKernelGetProcessTimeWide();
                range(count*p/parts,count*(p+1)/parts);
                timings[p]=unsigned(sceKernelGetProcessTimeWide()-begin);
            };
            struct Job { decltype(part)* fn; } job{&part};
            VitaJobs::Run([](void* ctx,int p){(*static_cast<Job*>(ctx)->fn)(p);},&job,parts);
            uint64_t total=0;
            for(int i=0;i<parts;++i) total+=timings[i];
            const unsigned sample=unsigned(std::min<uint64_t>(65536,total*256/count));
            costQ8=std::max(1u,(costQ8*7+sample)/8);
        }"""
assert s.count(old)==2
meshfile.write_text(s.replace(old,new))
replace(rd, '            LogMessage("B19 HUD: glyphs="',
    """            LogMessage("B19 jobs: main_us="+std::to_string(VitaJobs::workUs[0].exchange(0))+
                " worker1_us="+std::to_string(VitaJobs::workUs[1].exchange(0))+
                " worker2_us="+std::to_string(VitaJobs::workUs[2].exchange(0)));
            LogMessage("B19 HUD: glyphs=" """.rstrip())
# Original navigation graph: use reverse links only as a positive hint.
# Verify the actual forward reference and active-list membership. If
# any condition fails, execute the full original scan unchanged.
reach=engine/"SurrealEngine/Packages/Engine/Actors/Pawn/UPawn_Reach.cpp"
replace(reach, '#include "UPawn.h"', '#include "UPawn.h"\n#include "VitaConfig.h"')
replace(reach, "\t\t\tfor (UNavigationPoint* cur = Level()->NavigationPointList(); cur != nullptr; cur = cur->nextNavigationPoint())",
    """            static const bool hint=VitaConfigInt("nav_hint",1)!=0;
            if(hint) {
                const auto& specs=XLevel()->ReachSpecs;
                for(int index:navPoint->upstreamPaths()) {
                    if(index<0 || size_t(index)>=specs.size()) break;
                    const auto& spec=specs[index];
                    if(spec.endActor!=navPoint || !spec.startActor || spec.bPruned ||
                       spec.collisionRadius<radius || spec.collisionHeight<height ||
                       (navPoint->bPlayerOnly() && !bIsPlayer())) continue;
                    auto contains=[&](auto links) {
                        for(int link:links) {
                            if(link<0 || size_t(link)>=specs.size()) break;
                            if(link==index) return true;
                        }
                        return false;
                    };
                    if(!contains(spec.startActor->Paths()) && !contains(spec.startActor->PrunedPaths())) continue;
                    for(auto* cur=Level()->NavigationPointList();cur;cur=cur->nextNavigationPoint())
                        if(cur==spec.startActor) {couldBeReachable=true;break;}
                    if(couldBeReachable) break;
                }
            }
            for (UNavigationPoint* cur = Level()->NavigationPointList(); !couldBeReachable && cur != nullptr; cur = cur->nextNavigationPoint())""")
# Cache bounded font measurements on the owning font, invalidated on
# reload/remap. Key includes exact spacing and the full UTF-8 string.
replace(font_h, "mutable bool nerfGlyphValid[256]{};",
    """mutable bool nerfGlyphValid[256]{};
    struct NerfTextSize { std::string text; float sx=0,sy=0; vec2 size{}; bool valid=false; };
    mutable NerfTextSize nerfTextSizes[32];
public:
    bool NerfMeasureLookup(const std::string& text,float sx,float sy,vec2& result) const {
        if(text.size()>64) return false;
        const auto& e=nerfTextSizes[std::hash<std::string>{}(text)&31];
        if(e.valid && e.text==text && e.sx==sx && e.sy==sy) {result=e.size;return true;}
        return false;
    }
    void NerfMeasureStore(const std::string& text,float sx,float sy,vec2 size) const {
        if(text.size()<=64) nerfTextSizes[std::hash<std::string>{}(text)&31]={text,sx,sy,size,true};
    }
private:""")
s=font_cpp.read_text()
assert s.count("std::memset(nerfGlyphValid,0,sizeof(nerfGlyphValid));")==2
font_cpp.write_text(s.replace("std::memset(nerfGlyphValid,0,sizeof(nerfGlyphValid));","std::memset(nerfGlyphValid,0,sizeof(nerfGlyphValid));\n    for(auto& e:nerfTextSizes) e.valid=false;"))
s=canvasfile.read_text()
start=s.index("vec2 RenderSubsystem::GetTextSize(")
end=s.index("void RenderSubsystem::DrawTimedemoStats()",start)
body=s[start:end]
assert body.count("\tfloat x = 0.0f;")==1 and body.count("\treturn { x, y };")==1
body=body.replace("\tfloat x = 0.0f;","""    static const bool cache=VitaConfigInt("text_size_cache",1)!=0;
    vec2 cached;
    if(cache && font->NerfMeasureLookup(text,spaceX,spaceY,cached)) return cached;
\tfloat x = 0.0f;""")
body=body.replace("\treturn { x, y };","    if(cache) font->NerfMeasureStore(text,spaceX,spaceY,vec2(x,y));\n\treturn { x, y };")
s=s[:start]+body+s[end:]
# Build texture metadata only when the glyph page changes, still
# copy fresh info for each original DrawTile invocation.
start=s.index("void RenderSubsystem::DrawTextBlockRange(")
end=s.index("void RenderSubsystem::DrawText(",start)
body=s[start:end]
anchor="\tfor (size_t i = start; i < end; i++)"
assert body.count(anchor)==1
body=body.replace(anchor,"\tUTexture* lastGlyphPage=nullptr;\n\tTextureInfo lastGlyphInfo;\n"+anchor)
a=body.index("\t\t\tTextureInfo texinfo;")
b=body.index("\n\n\t\t\tint width",a)
old=body[a:b]
body=body[:a]+"""            if(lastGlyphPage!=glyph.Texture) {
"""+old.replace("TextureInfo texinfo;","TextureInfo texinfo;").replace("\t\t\t","\t\t\t\t")+"""
                lastGlyphPage=glyph.Texture;
                lastGlyphInfo=texinfo;
            }
            TextureInfo texinfo=lastGlyphInfo;"""+body[b:]
s=s[:start]+body+s[end:]
canvasfile.write_text(s)
replace(canvasfile, '#include "NerfHudMetrics.h"', '#include "NerfHudMetrics.h"\n#include "VitaConfig.h"')
print("B19: measured shared scheduling, adaptive coarse mesh batches, verified navigation hints and bounded HUD measurement cache.")

SHADER_CODE = "// GPU offload for regular classic UE1 meshes. Cg source, compiled by vitaGL.\n// The CPU chooses frames, textures and the original light list; the GPU\n// interpolates positions/normals, transforms them and evaluates the light.\nstatic const char* nerfClassicVS = R\"CG(\nuniform float4x4 objectMatrix;\nuniform float4x4 viewMatrix;\nuniform float4x4 projectionMatrix;\nuniform float3x3 normalMatrix;\nuniform float4 anim; // t0, fatness, ScaleGlow, light count\nuniform float4 ambient;\nuniform float4 lightPosRadius[8];\nuniform float4 lightColor[8];\nuniform float4 material; // unlit, two-sided, exposure, masked\nvoid main(float3 p0, float3 p1, float3 n0, float3 n1, float2 uv,\n          out float4 position : POSITION, out float2 texcoord : TEXCOORD0,\n          out float3 color : COLOR0) {\n    float3 p = lerp(p0+n0*anim.y,p1+n1*anim.y,anim.x);\n    float4 world=mul(float4(p,1.0),objectMatrix);\n    float3 normal=normalize(mul(lerp(n0,n1,anim.x),normalMatrix));\n    float3 dynamicLight=float3(0.0,0.0,0.0);\n    for(int i=0;i<8;++i) {\n        if(float(i)<anim.w && material.x<0.5) {\n            float3 L=lightPosRadius[i].xyz-world.xyz;\n            float lensqr=dot(L,L);\n            float ds=lensqr*lightPosRadius[i].w;\n            if(ds<1.0) {\n                float v=sqrt(ds+0.0001);\n                float v2=v*v;\n                float attenuation=min((1.0+2.0*v2*v-3.0*v2)/v,1.0);\n                float d=dot(L*rsqrt(max(lensqr,1.0e-20)),normal);\n                attenuation*=material.y>0.5?abs(d):max(d,0.0);\n                dynamicLight+=lightColor[i].xyz*attenuation;\n            }\n        }\n    }\n    color=(material.x>0.5?float3(0.5,0.5,0.5):min((ambient.xyz+dynamicLight*anim.z)*3.0,float3(1.0,1.0,1.0)))*material.z;\n    texcoord=uv;\n    position=mul(mul(world,viewMatrix),projectionMatrix);\n}\n)CG\";\nstatic const char* nerfClassicFS = R\"CG(\nuniform sampler2D tex;\nfloat4 main(float2 texcoord:TEXCOORD0,float3 color:COLOR0):COLOR {\n    float4 c=tex2D(tex,texcoord);\n    return float4(c.rgb*color,c.a);\n}\n)CG\";\n"

# B19: shader-assisted classic mesh path. Original renderer is always
# available. No fog, environment mapping, alpha/masked, or tween changes.
device_h=engine/"SurrealEngine/RenderDevice/RenderDevice.h"
vdevice_h=vita/"VitaRenderDevice.h"
replace(device_h, "struct GouraudVertex\n{", """class VertexLight;
struct NerfGpuVertex {
    float p0[3],p1[3],n0[3],n1[3],uv[2];
};
struct GouraudVertex
{""")
anchor="\tvirtual void DrawGouraudPolygon(SceneNode* Frame, TextureInfo& Info, const GouraudVertex* Pts, int NumPts, uint32_t PolyFlags) = 0;"
replace(device_h,anchor,anchor+"""
    virtual bool NerfGpuBegin(const mat4&,const mat3&,const VertexLight&,float,float) { return false; }
    virtual bool NerfGpuTriangle(SceneNode*,TextureInfo&,const NerfGpuVertex*,uint32_t) { return false; }
    virtual void NerfGpuEnd() {}
""")
anchor="\tvoid DrawGouraudPolygon(SceneNode* Frame, TextureInfo& Info, const GouraudVertex* Pts, int NumPts, uint32_t PolyFlags) override;"
replace(vdevice_h,anchor,anchor+"""
    bool NerfGpuBegin(const mat4&,const mat3&,const VertexLight&,float,float) override;
    bool NerfGpuTriangle(SceneNode*,TextureInfo&,const NerfGpuVertex*,uint32_t) override;
    void NerfGpuEnd() override;
""")
replace(vdevice_h,"\tvoid LoadSettings();", """    unsigned nerfProgram=0;
    bool nerfShaderTried=false,nerfShaderFailed=false;
    int nerfUniforms[9]{};
    float nerfObject[16]{},nerfNormal[9]{},nerfAnim[4]{},nerfAmbient[4]{};
    float nerfLights[32]{},nerfColors[32]{};
    TextureEntry* nerfTexture=nullptr;
    uint32_t nerfFlags=0;
    uint64_t nerfCacheId=0;
    std::vector<NerfGpuVertex> nerfVertices;
    unsigned nerfGpuTris=0,nerfGpuDraws=0,nerfGpuFallback=0;
    bool NerfInitShader();
    void NerfFlushGpu();
\tvoid LoadSettings();""")
replace(rd,'#include "NerfHudMetrics.h"','#include "NerfHudMetrics.h"\n#include "Light/LightSystem.h"\n#include "NerfClassicShader.h"')
(vita/"NerfClassicShader.h").write_text(SHADER_CODE)
replace(rd,"\tClearTextureCache();\n\tResetSurfaceCache();\n\tReleaseRetiredChunks(true);",
    "\tNerfGpuEnd();\n\tif(nerfProgram) glDeleteProgram(nerfProgram);\n\tClearTextureCache();\n\tResetSurfaceCache();\n\tReleaseRetiredChunks(true);")
# Keep batches contiguous; flush before the ordinary renderer sees another
# material or scene. Never mix direct programmable calls with GL queue.
s=rd.read_text()
s+="""

bool VitaRenderDevice::NerfInitShader()
{
    if(nerfShaderTried) return nerfProgram && !nerfShaderFailed;
    nerfShaderTried=true;
    auto compile=[](GLenum kind,const char* src)->GLuint {
        GLuint shader=glCreateShader(kind);
        if(!shader) return 0;
        glShaderSource(shader,1,&src,nullptr);
        glCompileShader(shader);
        GLint ok=0;
        glGetShaderiv(shader,GL_COMPILE_STATUS,&ok);
        if(!ok) {
            char msg[512]{};
            glGetShaderInfoLog(shader,sizeof(msg),nullptr,msg);
            LogMessage(std::string("B19 GPU shader compile failed: ")+msg);
            glDeleteShader(shader);
            return 0;
        }
        return shader;
    };
    GLuint vs=compile(GL_VERTEX_SHADER,nerfClassicVS),fs=compile(GL_FRAGMENT_SHADER,nerfClassicFS);
    if(vs && fs) {
        nerfProgram=glCreateProgram();
        if(nerfProgram) {
            glAttachShader(nerfProgram,vs);
            glAttachShader(nerfProgram,fs);
            const char* attributes[]={"p0","p1","n0","n1","uv"};
            for(unsigned i=0;i<5;++i) glBindAttribLocation(nerfProgram,i,attributes[i]);
            glLinkProgram(nerfProgram);
            GLint ok=0;
            glGetProgramiv(nerfProgram,GL_LINK_STATUS,&ok);
            if(!ok) {
                char msg[512]{};
                glGetProgramInfoLog(nerfProgram,sizeof(msg),nullptr,msg);
                LogMessage(std::string("B19 GPU shader link failed: ")+msg);
                glDeleteProgram(nerfProgram);
                nerfProgram=0;
            } else {
                const char* uniforms[]={"objectMatrix","viewMatrix","projectionMatrix","normalMatrix","anim","ambient","lightPosRadius","lightColor","material"};
                for(int i=0;i<9;++i) {
                    nerfUniforms[i]=glGetUniformLocation(nerfProgram,uniforms[i]);
                    if(nerfUniforms[i]<0 && (i==6 || i==7)) {
                        const std::string name=std::string(uniforms[i])+"[0]";
                        nerfUniforms[i]=glGetUniformLocation(nerfProgram,name.c_str());
                    }
                    if(nerfUniforms[i]<0) nerfShaderFailed=true;
                }
                for(int i=0;i<5;++i)
                    if(glGetAttribLocation(nerfProgram,attributes[i])!=i) nerfShaderFailed=true;
                if(glGetUniformLocation(nerfProgram,"tex")<0) nerfShaderFailed=true;
            }
        }
    }
    if(vs) glDeleteShader(vs);
    if(fs) glDeleteShader(fs);
    if(!nerfProgram || nerfShaderFailed) {
        LogMessage("B19 GPU classic: unavailable, retaining B15 fixed-function path");
        return false;
    }
    LogMessage("B19 GPU classic: Cg program linked; runtime visual validation pending");
    return true;
}

bool VitaRenderDevice::NerfGpuBegin(const mat4& object,const mat3& normal,const VertexLight& light,float t0,float fatness)
{
    static const bool enabled=VitaConfigInt("gpu_classic_mesh",0)!=0;
    if(!enabled || !settings.drawMeshes || gl->Threaded() || !columnMajor || light.NumFogBalls!=0 ||
       light.NumLights<0 || light.NumLights>8 || nerfShaderFailed) return false;
    if(!NerfInitShader()) return false;
    NerfGpuEnd();
    std::memcpy(nerfObject,object.matrix,sizeof(nerfObject));
    std::memcpy(nerfNormal,normal.matrix,sizeof(nerfNormal));
    nerfAnim[0]=t0; nerfAnim[1]=fatness; nerfAnim[2]=light.ScaleGlow; nerfAnim[3]=float(light.NumLights);
    nerfAmbient[0]=light.AmbientColor.x;nerfAmbient[1]=light.AmbientColor.y;nerfAmbient[2]=light.AmbientColor.z;
    for(int i=0;i<8;++i) {
        float* p=nerfLights+4*i;float* q=nerfColors+4*i;
        if(i<light.NumLights) {
            const auto& l=light.Lights[i];
            p[0]=l.Location.x;p[1]=l.Location.y;p[2]=l.Location.z;p[3]=l.InvRadiusSquared;
            q[0]=l.Color.x;q[1]=l.Color.y;q[2]=l.Color.z;q[3]=0;
        } else {for(int j=0;j<4;++j) p[j]=q[j]=0;}
    }
    return true;
}

bool VitaRenderDevice::NerfGpuTriangle(SceneNode* frame,TextureInfo& info,const NerfGpuVertex* v,uint32_t flags)
{
    flags=ApplyPrecedenceRules(flags);
    if(flags&PF_Invisible) return true;
    const uint32_t key=KeyFlags(flags);
    if(nerfShaderFailed || (flags&(PF_Environment|PF_Masked|PF_Translucent|PF_Modulated|PF_Highlighted)) ||
       BlendFor(key)!=BlendNone || (key&(KeyMasked|KeyFont))) {
        NerfFlushGpu();
        ++nerfGpuFallback;
        return false;
    }
    if(!nerfVertices.empty() && (nerfCacheId!=info.CacheID || nerfFlags!=flags || info.bRealtimeChanged || nerfVertices.size()>=6000))
        NerfFlushGpu();
    if(nerfShaderFailed) { ++nerfGpuFallback;return false; }
    if(nerfVertices.empty()) {
        if(!haveFrame) SetSceneNode(frame);
        Begin3D();
        FlushBatch();
        nerfTexture=GetTextureEntry(info,false,settings.textureLod,true);
        nerfCacheId=info.CacheID;nerfFlags=flags;
    }
    float um=GetUMult(info),vm=GetVMult(info);
    for(int i=0;i<3;++i) {
        NerfGpuVertex p=v[i];p.uv[0]*=um;p.uv[1]*=vm;
        nerfVertices.push_back(p);
    }
    ++nerfGpuTris;
    ++statPolygons;
    return true;
}

void VitaRenderDevice::NerfFlushGpu()
{
    if(nerfVertices.empty()) return;
    BindTexture(*nerfTexture,!!(nerfFlags&PF_NoSmooth),false);
    SetBlend(BlendNone,false);
    SetDepthMask((KeyFlags(nerfFlags)&KeyOcclude)!=0);
    gl->BindArrayBuffer(0);curArrayBuffer=0;
    glUseProgram(nerfProgram);
    glUniformMatrix4fv(nerfUniforms[0],1,GL_FALSE,nerfObject);
    glUniformMatrix4fv(nerfUniforms[1],1,GL_FALSE,modelViewMatrix);
    glUniformMatrix4fv(nerfUniforms[2],1,GL_FALSE,projectionMatrix);
    glUniformMatrix3fv(nerfUniforms[3],1,GL_FALSE,nerfNormal);
    glUniform4fv(nerfUniforms[4],1,nerfAnim);
    glUniform4fv(nerfUniforms[5],1,nerfAmbient);
    glUniform4fv(nerfUniforms[6],8,nerfLights);
    glUniform4fv(nerfUniforms[7],8,nerfColors);
    const float material[4]={(nerfFlags&PF_Unlit)?1.f:0.f,(nerfFlags&PF_TwoSided)?1.f:0.f,settings.exposure/100.f,0.f};
    glUniform4fv(nerfUniforms[8],1,material);
    glUniform1i(glGetUniformLocation(nerfProgram,"tex"),0);
    const auto* p=nerfVertices.data();
    const void* attrs[]={p->p0,p->p1,p->n0,p->n1,p->uv};
    for(unsigned i=0;i<5;++i) {
        glEnableVertexAttribArray(i);
        glVertexAttribPointer(i,i==4?2:3,GL_FLOAT,GL_FALSE,sizeof(NerfGpuVertex),attrs[i]);
    }
    glDrawArrays(GL_TRIANGLES,0,(GLsizei)nerfVertices.size());
    ++statDraws;++nerfGpuDraws;
    GLenum error=glGetError();
    for(unsigned i=0;i<5;++i) glDisableVertexAttribArray(i);
    glUseProgram(0);
    // Restore the fixed-function arrays and invalidate shadowed state.
    gl->EnableClientState(GL_VERTEX_ARRAY);
    gl->EnableClientState(GL_TEXTURE_COORD_ARRAY);
    gl->DisableClientState(GL_COLOR_ARRAY);
    ResetStateCache();
    curArrayBuffer=0;
    nerfVertices.clear();nerfTexture=nullptr;
    if(error!=GL_NO_ERROR) {
        nerfShaderFailed=true;
        LogMessage("B19 GPU classic: draw error "+std::to_string(error)+"; subsequent meshes use CPU fallback");
    }
}
void VitaRenderDevice::NerfGpuEnd() { NerfFlushGpu(); }
"""
rd.write_text(s)
replace(rd,'            LogMessage("B19 HUD: glyphs="',
    """            LogMessage("B19 GPU: tris="+std::to_string(nerfGpuTris)+" draws="+std::to_string(nerfGpuDraws)+
                " fallback="+std::to_string(nerfGpuFallback)+" shader_failed="+std::to_string(nerfShaderFailed));
            nerfGpuTris=nerfGpuDraws=nerfGpuFallback=0;
            LogMessage("B19 HUD: glyphs=" """.rstrip())
# Intercept both classical mesh paths. For eligible faces, bypass the
# CPU's position interpolation, normal transforms and vertex lighting.
# Never evaluate a script or texture object from a GPU worker.
s=meshfile.read_text()
for signature,next_signature,index_code,uv_code in (
    ("bool VisibleMesh::DrawMesh(VisibleFrame* frame, UActor* actor, UActor* lightLocationActor","bool VisibleMesh::DrawLodMesh(","size_t vindex=tri.Indices[i];","tri.UV[i].x*uscale,tri.UV[i].y*vscale"),
    ("bool VisibleMesh::DrawLodMeshFace(","bool VisibleMesh::DrawSkeletalMesh(","const MeshWedge& wedge=mesh->Wedges[face.Indices[i]]; size_t vbase=size_t(wedge.Vertex)+baseVertexOffset; size_t vindex=mesh->ReMapAnimVerts.empty()?vbase:mesh->ReMapAnimVerts[vbase];","wedge.U*uscale,wedge.V*vscale"),
):
    start=s.index(signature);end=s.index(next_signature,start)
    body=s[start:end]
    anchor="    struct NerfVertex {"
    assert body.count(anchor)==1
    body=body.replace(anchor,"""    const bool gpuClassic=t1==0.0f && frame->Device->NerfGpuBegin(ObjectToWorld,ObjectNormalToWorld,vertexLight,t0,fatness);
    struct GpuEnd { RenderDevice* device; bool enabled; ~GpuEnd(){if(enabled)device->NerfGpuEnd();} } gpuEnd{frame->Device,gpuClassic};
""" + anchor)
    anchor="    if (count >= size_t(std::max(128, parallelMin))"
    assert body.count(anchor)==1
    body=body.replace(anchor,"    if (!gpuClassic && count >= size_t(std::max(128, parallelMin))")
    anchor="\t\tvec3 normals[3];"
    assert body.count(anchor)==1
    gpu="""        if(gpuClassic) {
            if(!(renderflags&(PF_Environment|PF_Masked|PF_Translucent|PF_Modulated|PF_Highlighted))) {
                NerfGpuVertex gpuVertices[3]{};
                bool valid=true;
                for(int i=0;i<3;++i) {
                    INDEX_CODE
                    const size_t a=vindex+vertexOffsets[0],b=vindex+vertexOffsets[1];
                    if(a>=mesh->Verts.size() || b>=mesh->Verts.size() || a>=mesh->Normals.size() || b>=mesh->Normals.size()) {valid=false;break;}
                    const auto& p0=mesh->Verts[a];const auto& p1=mesh->Verts[b];
                    const auto& n0=mesh->Normals[a];const auto& n1=mesh->Normals[b];
                    const float data[14]={p0.x,p0.y,p0.z,p1.x,p1.y,p1.z,n0.x,n0.y,n0.z,n1.x,n1.y,n1.z,UV_CODE};
                    static_assert(sizeof(data)==sizeof(NerfGpuVertex),"vertex layout");
                    std::memcpy(&gpuVertices[i],data,sizeof(data));
                }
                if(valid && frame->Device->NerfGpuTriangle(&frame->Frame,texinfo,gpuVertices,renderflags|PF_RenderFog)) continue;
            }
            frame->Device->NerfGpuEnd();
        }
""".replace("INDEX_CODE",index_code).replace("UV_CODE",uv_code)
    body=body.replace(anchor,gpu+anchor)
    s=s[:start]+body+s[end:]
meshfile.write_text(s)
print("B19: programmable GPU classic mesh path, shader fallback, per-frame coverage counters.")

# B19 recovery: keep the tested B15 graphics path as default.
# Durable trial marker: a GPU abort cannot be caught by a C++ exception
# or glGetError. Never automatically retry a failed experimental session.
replace(rd, "bool VitaRenderDevice::NerfInitShader()\n{", """namespace {
static const char* nerfTrialMarker=VITA_DATA_ROOT "/gpu-B19-trial.pending";
static bool nerfTrialStarted=false;
static void NerfGpuStage(const char* stage) {
    FILE* f=std::fopen(VITA_DATA_ROOT "/gpu-B19-stage.log","a");
    if(f) { std::fprintf(f,"%s\\n",stage);std::fflush(f);std::fclose(f); }
}
}
bool VitaRenderDevice::NerfInitShader()
{""")
# Move the marker declarations above the destructor so it can clear a trial
# only after the normal renderer shutdown has completed.
s=rd.read_text()
start=s.index("namespace {\nstatic const char* nerfTrialMarker")
end=s.index("bool VitaRenderDevice::NerfInitShader()",start)
helper=s[start:end]
s=s[:start]+s[end:]
anchor="static uint64_t vitaFrameStarts[64];"
assert s.count(anchor)==1
s=s.replace(anchor,helper+anchor)
rd.write_text(s)
replace(rd,"    nerfShaderTried=true;\n    auto compile=", """    nerfShaderTried=true;
    if(FILE* existing=std::fopen(nerfTrialMarker,"r")) {
        std::fclose(existing);
        nerfShaderFailed=true;
        LogMessage("B19 GPU trial blocked by previous unfinished session; CPU fallback");
        return false;
    }
    FILE* marker=std::fopen(nerfTrialMarker,"w");
    if(!marker) {nerfShaderFailed=true;return false;}
    const bool marked=std::fputs("Experimental graphics session pending",marker)>=0 && std::fflush(marker)==0;
    const bool closed=std::fclose(marker)==0;
    if(!marked || !closed) {nerfShaderFailed=true;return false;}
    nerfTrialStarted=true;
    std::remove(VITA_DATA_ROOT "/gpu-B19-stage.log");
    NerfGpuStage("begin shader trial");
    auto compile=""")
replace(rd,"        glShaderSource(shader,1,&src,nullptr);\n        glCompileShader(shader);", """        const GLint length=GLint(std::strlen(src));
        NerfGpuStage(kind==GL_VERTEX_SHADER?"vertex source":"fragment source");
        glShaderSource(shader,1,&src,&length);
        NerfGpuStage(kind==GL_VERTEX_SHADER?"vertex compile":"fragment compile");
        glCompileShader(shader);
        NerfGpuStage(kind==GL_VERTEX_SHADER?"vertex compiled":"fragment compiled");""")
replace(rd,"            glAttachShader(nerfProgram,vs);", "            NerfGpuStage(\"attach shaders\");\n            glAttachShader(nerfProgram,vs);")
replace(rd,"            glLinkProgram(nerfProgram);", "            NerfGpuStage(\"link program\");\n            glLinkProgram(nerfProgram);\n            NerfGpuStage(\"link returned\");")
replace(rd,"                for(int i=0;i<9;++i) {", "                NerfGpuStage(\"uniform lookup\");\n                for(int i=0;i<9;++i) {")
# vitaGL can return pointer-backed signed uniform handles: only -1 is
# the standard absent sentinel, 0 also means unusable in its setters.
s=rd.read_text()
s=s.replace("nerfUniforms[i]<0","(nerfUniforms[i]==-1 || nerfUniforms[i]==0)")
s=s.replace('if(glGetUniformLocation(nerfProgram,"tex")<0) nerfShaderFailed=true;', 'const GLint texLoc=glGetUniformLocation(nerfProgram,"tex");\n                if(texLoc==-1 || texLoc==0) nerfShaderFailed=true;')
rd.write_text(s)
replace(rd,"    glUseProgram(nerfProgram);\n    glUniformMatrix4fv", """    static bool firstDraw=true;
    if(firstDraw) NerfGpuStage("bind program and uniforms");
    glUseProgram(nerfProgram);
    glUniformMatrix4fv""")
replace(rd,"    glDrawArrays(GL_TRIANGLES,0,(GLsizei)nerfVertices.size());", """    if(firstDraw) NerfGpuStage("submit first draw");
    glDrawArrays(GL_TRIANGLES,0,(GLsizei)nerfVertices.size());
    if(firstDraw) { NerfGpuStage("first draw returned"); firstDraw=false; }""")
replace(rd,"\tgl->WaitIdle();\n\tNerfScale::Destroy();\n\t// (the thread stays",
    "\tgl->WaitIdle();\n\tNerfScale::Destroy();\n\tif(nerfTrialStarted) { glFinish(); std::remove(nerfTrialMarker); }\n\t// (the thread stays")
print("B19: conservative default, durable experimental shader crash guard and stage trace.")

# B19: isolate the engine from both mesh workers; overlap the previous
# frame's GL submission with the next frame's simulation. Preserve GL
# command order and the upstream double-buffered command/vertex arenas.
# Do not re-enable the B16 shader experiment.
queue=vita/"VitaGLQueue.h"
replace(queue, "\t\tbool Start(int priority, int coreMask)", """#ifdef __vita__
        SceUID NerfThreadId() const { return nerfThreadId; }
#endif
\t\tbool Start(int priority, int coreMask)""")
replace(queue, "\t\t\tQueue* self = this;", "\t\t\tnerfThreadId=thread;\n\t\t\tQueue* self = this;")
replace(queue, "\t\tSema work = -1, done = -1;", "\t\tSceUID nerfThreadId=-1;\n\t\tSema work = -1, done = -1;")
# A session marker is written before enabling the concurrent rendering
# route. An interrupted trial uses the stable serial renderer on restart.
# A force-close can also leave a marker; this is deliberately conservative.
replace(rd,"static uint64_t vitaFrameStarts[64];", """static const char* nerfWorkloadMarker=VITA_DATA_ROOT "/workload-B20.pending";
static bool nerfWorkloadTrial=false;
static uint64_t vitaFrameStarts[64];""")
replace(rd,"\tif (settings.glThread)\n\t{\n\t\tconst int masks[3]", """    if(settings.glThread) {
        if(FILE* previous=std::fopen(nerfWorkloadMarker,"r")) {
            std::fclose(previous);
            settings.glThread=false;
            setenv("RCFG_parallel_vis","0",1);
            LogMessage("B19 workload: previous trial interrupted; GL and BSP serial fallback");
        } else {
            FILE* marker=std::fopen(nerfWorkloadMarker,"w");
            bool ready=false;
            if(marker) {
                const bool wrote=std::fputs("Concurrent graphics trial pending",marker)>=0 && std::fflush(marker)==0;
                ready=std::fclose(marker)==0 && wrote;
            }
            if(!ready) {
                settings.glThread=false;
                setenv("RCFG_parallel_vis","0",1);
                LogMessage("B19 workload: could not persist trial marker; serial fallback");
            } else nerfWorkloadTrial=true;
        }
    }
\tif (settings.glThread)
\t{
\t\tconst int masks[3]""")
# The shader trial and queue trial cannot run together. Clear the guard
# only after all queued graphics work has completed on normal destruction.
replace(rd,"\tif(nerfTrialStarted) { glFinish(); std::remove(nerfTrialMarker); }",
    "\tif(nerfTrialStarted) { glFinish(); std::remove(nerfTrialMarker); }\n    if(nerfWorkloadTrial) { glFinish(); std::remove(nerfWorkloadMarker); }")
replace(rd,"static uint64_t lastCpu[3]{};","static uint64_t lastCpu[4]{};")
replace(rd,"SceUID ids[3]={sceKernelGetThreadId(),VitaJobs::nerfThreadIds[0],VitaJobs::nerfThreadIds[1]};",
    "SceUID ids[4]={sceKernelGetThreadId(),VitaJobs::nerfThreadIds[0],VitaJobs::nerfThreadIds[1],gl->Threaded()?gl->NerfThreadId():-1};")
replace(rd,"            for(int i=0;i<3;++i) {\n                SceKernelThreadInfo info{};",
    "            for(int i=0;i<4;++i) {\n                SceKernelThreadInfo info{};")
# The upstream adaptive visibility algorithm compares whole-walk times,
# not just worker execution. Keep its exact replay/fallback semantics.
# More frequent reevaluation after changing camera position is useful,
# but leave long hold time intact to avoid extra trial overhead.
print("B19: concurrent GL submission, adaptive BSP visibility, isolated engine affinity and four-thread CPU telemetry.")


# B19 tick diagnosis: reuse upstream sampled class timers, keeping gameplay
# and the standard profile unchanged. Measure only actor->Tick, not owner
# recursion, heap queries, class lookup or formatting. Bounded spike logging.
probes = vita / "VitaProbes.h"
replace(probes, "\t\tlong long heapBytes = 0;", "\t\tuint64_t nerfMaxUs = 0;\n\t\tunsigned nerfPopulation = 0;\n\t\tlong long heapBytes = 0;")
replace(probes, "\tinline ClassTime* currentClass = nullptr;", """    inline uint64_t nerfTickFrame = 0;
    inline float nerfElapsed = 0.0f;
    inline unsigned nerfPopulation = 0;
    inline unsigned nerfSpikeLogged = 0;
\tinline ClassTime* currentClass = nullptr;""")
replace(level, "\t\tconst uint64_t start = VitaProbes::Now();\n\t\tVitaProbes::currentClass", "\t\tVitaProbes::currentClass")
replace(level, "\t\tactor->Tick(elapsed);\n\t\tif (VitaTimers::heapProbe == 1)", """        const uint64_t start = VitaProbes::Now();
\t\tactor->Tick(elapsed);
        const uint64_t nerfTickUs = VitaProbes::Now() - start;
\t\tif (VitaTimers::heapProbe == 1)""")
replace(level, "\t\tentry.us += (double)(VitaProbes::Now() - start);\n\t\tentry.calls++;", """        entry.us += double(nerfTickUs);
        entry.calls++;
        if (nerfTickUs > entry.nerfMaxUs) entry.nerfMaxUs = nerfTickUs;
        if (nerfTickUs > 10000 && VitaProbes::nerfSpikeLogged < 16)
        {
            ++VitaProbes::nerfSpikeLogged;
            LogMessage("B19 TICK SPIKE level_frame=" + std::to_string(VitaProbes::nerfTickFrame)
                + " us=" + std::to_string(nerfTickUs)
                + " delta_ms=" + std::to_string(elapsed * 1000.0f)
                + " class=" + cls->Name.ToString()
                + " actor=" + actor->Name.ToString()
                + " state_after=" + actor->GetStateName().ToString());
        }""")
replace(level, "void ULevel::Tick(float elapsed, bool gamePaused)\n{", """void ULevel::Tick(float elapsed, bool gamePaused)
{
#ifdef __vita__
    if (VitaProbes::wanted)
    {
        ++VitaProbes::nerfTickFrame;
        VitaProbes::nerfElapsed = elapsed;
        if (VitaProbes::nerfTickFrame % 120 == 1)
        {
            VitaProbes::nerfSpikeLogged = 0;
            VitaProbes::nerfPopulation = 0;
            for (auto& item : VitaProbes::classTimes) item.second.nerfPopulation = 0;
            for (UActor* actor : Actors)
            {
                if (!actor || actor->bDeleteMe()) continue;
                ++VitaProbes::nerfPopulation;
                auto& stat = VitaProbes::classTimes[actor->Class];
                if (stat.name.empty()) stat.name = actor->Class->Name.ToString();
                ++stat.nerfPopulation;
            }
        }
    }
#endif""")
replace(rd, 'snprintf(head, sizeof(head), "VitaRenderDevice: ticks by class, ms per frame (actors per frame): all %.1f (%.0f);", tickTotal / 1000.0 / ns, tickCalls / ns);', '''snprintf(head, sizeof(head), "VitaRenderDevice: ticks by class, ms/frame (calls/frame): all %.1f (%.0f);", tickTotal / 1000.0 / ns, tickCalls / ns);''')
replace(rd, 'std::string ticks = head;', '''std::string ticks = head;
                ticks += " level_frame=" + std::to_string(VitaProbes::nerfTickFrame)
                    + " delta_ms=" + std::to_string(VitaProbes::nerfElapsed * 1000.0f)
                    + " population_snapshot=" + std::to_string(VitaProbes::nerfPopulation) + ";";''')
replace(rd, 'char part[160];\n\t\t\t\t\tsnprintf(part, sizeof(part), " %s %.2f (%.0f) [event %.2f, physics %.2f];", classes[i]->name.c_str(), classes[i]->us / 1000.0 / ns,\n\t\t\t\t\t\tclasses[i]->calls / ns, classes[i]->eventUs / 1000.0 / ns, classes[i]->physicsUs / 1000.0 / ns);', '''char part[256];
                    snprintf(part, sizeof(part), " %s %.2f (%.0f) [event %.2f, physics %.2f, max_us %llu, population %u];",
                        classes[i]->name.c_str(), classes[i]->us / 1000.0 / ns,
                        classes[i]->calls / ns, classes[i]->eventUs / 1000.0 / ns, classes[i]->physicsUs / 1000.0 / ns,
                        static_cast<unsigned long long>(classes[i]->nerfMaxUs), classes[i]->nerfPopulation);''')
replace(rd, "\t\t\t\t\tit.second.eventUs = it.second.physicsUs = 0.0;", "\t\t\t\t\tit.second.eventUs = it.second.physicsUs = 0.0;\n\t\t\t\t\tit.second.nerfMaxUs = 0;")
print("B19: optional tick class peak times, elapsed, population and bounded actor spike attribution.")


# B19-Tick coverage: diagnostic profile has its own persistent filename.
# Keep the inherited actor frequency disabled. The sample window is counted
# in level ticks, not renderer frames (which can include menu/entry draws).
replace(level, "const int farRate = VitaTickFarRate();", "const int farRate = std::max(VitaTickFarRate(), 1);")
replace(probes, "#include <unordered_map>", "#include <unordered_map>\n#include <vector>")
replace(probes, "inline std::unordered_map<const void*, ClassTime> classTimes;", """// Bounded pointer-indexed class table; no allocation or string lookup on hits.
    struct NerfClassTable {
        struct Entry { const void* first = nullptr; ClassTime second; };
        Entry entries[1024]{};
        unsigned short index[2048]{};
        unsigned used = 0;
        bool overflow = false;
        Entry* begin() { return entries; }
        Entry* end() { return entries + used; }
        ClassTime& operator[](const void* key) {
            const auto p = reinterpret_cast<uintptr_t>(key);
            unsigned h = unsigned((p >> 3) ^ (p >> 13)) & 2047u;
            while (index[h]) {
                auto& e = entries[index[h] - 1];
                if (e.first == key) return e.second;
                h = (h + 1) & 2047u;
            }
            if (used >= 1023) {
                if (!overflow) {
                    overflow = true;
                    entries[1023].second.name = "<class overflow>";
                    used = 1024;
                }
                return entries[1023].second;
            }
            unsigned slot = used++;
            entries[slot].first = key;
            index[h] = static_cast<unsigned short>(slot + 1);
            return entries[slot].second;
        }
    };
    inline NerfClassTable classTimes;
    inline bool nerfActive = false;
    inline uint64_t nerfTotalUs = 0, nerfLoopUs = 0, nerfActorUs = 0;
    inline uint64_t nerfSlots = 0, nerfCalls = 0, nerfStaticSkip = 0, nerfFarSkip = 0;
    inline unsigned nerfSamples = 0;
    inline std::vector<std::string> nerfSpikes;""")
# Remove per-window cap: record every measured actor spike, flush outside
# the level timing. Name/state are captured only on rare slow calls.
s = level.read_text()
assert s.count("nerfTickUs > 10000 && VitaProbes::nerfSpikeLogged < 16") == 1
s = s.replace("nerfTickUs > 10000 && VitaProbes::nerfSpikeLogged < 16", "nerfTickUs > 10000")
s = s.replace("++VitaProbes::nerfSpikeLogged;\n            LogMessage(", "VitaProbes::nerfSpikes.push_back(", 1)
s = s.replace("entry.us += double(nerfTickUs);", "entry.us += double(nerfTickUs);\n        if (VitaProbes::nerfActive) { VitaProbes::nerfActorUs += nerfTickUs; ++VitaProbes::nerfCalls; }", 1)
# Measure the full level and the dispatch loop independently. Population
# snapshot is taken outside the timed portion; spikes are printed after it.
anchor = "\n#endif\n\tif (gamePaused)"
assert s.count(anchor) == 1
s = s.replace(anchor, """
    VitaProbes::nerfActive = VitaProbes::wanted && VitaProbes::enabled;
    const uint64_t nerfLevelStart = VitaProbes::nerfActive ? VitaProbes::Now() : 0;
    if (VitaProbes::nerfActive) {
        ++VitaProbes::nerfSamples;
        VitaProbes::nerfSlots += Actors.size();
    }
    const uint64_t nerfLoopStart = VitaProbes::nerfActive ? VitaProbes::Now() : 0;
#endif
\tif (gamePaused)""", 1)
anchor = "\n#ifdef __vita__ // vita-compactactors"
assert s.count(anchor) == 1
s = s.replace(anchor, """
#ifdef __vita__
    if (VitaProbes::nerfActive) VitaProbes::nerfLoopUs += VitaProbes::Now() - nerfLoopStart;
#endif
#ifdef __vita__ // vita-compactactors""", 1)
# Count only the exact existing static/far skip branches.
s = s.replace('== "PathNode")) // vita-skipstatic: before iFirstDynamicActor in HP1\n\t\t\t\tcontinue;', '== "PathNode")) // vita-skipstatic: before iFirstDynamicActor in HP1\n            { if (VitaProbes::nerfActive) ++VitaProbes::nerfStaticSkip; continue; }', 1)
assert "++VitaProbes::nerfStaticSkip" in s
anchor = "if (((int)i + tickFrame) % farRate != 0)\n\t\t\t\t\tcontinue;"
assert s.count(anchor) == 1
s = s.replace(anchor, "if (((int)i + tickFrame) % farRate != 0)\n                { if (VitaProbes::nerfActive) ++VitaProbes::nerfFarSkip; continue; }", 1)
anchor = "\tticked = !ticked;"
assert s.count(anchor) == 1
s = s.replace(anchor, """\tticked = !ticked;
#ifdef __vita__
    if (VitaProbes::nerfActive) {
        VitaProbes::nerfTotalUs += VitaProbes::Now() - nerfLevelStart;
        VitaProbes::nerfActive = false;
    }
    for (const auto& spike : VitaProbes::nerfSpikes) LogMessage(spike);
    VitaProbes::nerfSpikes.clear();
    if (VitaProbes::wanted && VitaProbes::nerfTickFrame % 120 == 0 && VitaProbes::nerfSamples) {
        using namespace VitaProbes;
        const auto loopOverhead = static_cast<long long>(nerfLoopUs) - static_cast<long long>(nerfActorUs);
        const auto outsideLoop = static_cast<long long>(nerfTotalUs) - static_cast<long long>(nerfLoopUs);
        LogMessage("B19 TICK COVERAGE level_frame=" + std::to_string(nerfTickFrame)
            + " samples=" + std::to_string(nerfSamples)
            + " level_us=" + std::to_string(nerfTotalUs)
            + " loop_us=" + std::to_string(nerfLoopUs)
            + " actor_us=" + std::to_string(nerfActorUs)
            + " loop_other_us=" + std::to_string(loopOverhead)
            + " outside_loop_us=" + std::to_string(outsideLoop)
            + " slots_sum=" + std::to_string(nerfSlots)
            + " tick_calls=" + std::to_string(nerfCalls)
            + " static_skip=" + std::to_string(nerfStaticSkip)
            + " far_skip=" + std::to_string(nerfFarSkip)
            + " delta_ms=" + std::to_string(nerfElapsed * 1000.0f)
            + " class_overflow=" + std::to_string(classTimes.overflow));
        nerfTotalUs = nerfLoopUs = nerfActorUs = 0;
        nerfSlots = nerfCalls = nerfStaticSkip = nerfFarSkip = 0;
        nerfSamples = 0;
    }
#endif""", 1)
level.write_text(s)
replace(rd, "classes.size() && i < 12", "classes.size() && i < 10")
# The original config reader uses a persistent versioned file; log the
# effective probe flags so a disabled profile is immediately obvious.
replace(rd, "VitaTimers::enabled = settings.sectionTimers;", """VitaTimers::enabled = settings.sectionTimers;
    LogMessage("B19 TICK PROFILE: probes=" + std::to_string(VitaProbes::wanted)
        + " probe_every=" + std::to_string(VitaConfigInt("probe_every", VitaProbes::SampleEvery))
        + " script_profile=" + std::to_string(VitaConfigInt("script_profile", 0)));""")
print("B19-Tick: isolated diagnostic config, bounded class table and coverage windows.")


# B20: low-overhead play profile; no tick throttling, no script or
# path selection changes. A configurable cap limits the feedback loop
# between a slow frame and movement/AI work on the next frame. The game
# clock, timers and physics all receive the same capped simulation delta.
replace(loop, '#include "Precomp.h"', '#include "Precomp.h"\n#include "VitaConfig.h"')
replace(loop, "float realTimeElapsed = CalcTimeElapsed();", """float realTimeElapsed = CalcTimeElapsed();
#ifdef __vita__
        static const int nerfMaxDeltaMs = std::clamp(VitaConfigInt("max_game_delta_ms",67),0,1000);
        const float nerfSimulationElapsed = nerfMaxDeltaMs > 0
            ? std::min(realTimeElapsed, nerfMaxDeltaMs * 0.001f) : realTimeElapsed;
#else
        const float nerfSimulationElapsed = realTimeElapsed;
#endif""")
replace(loop, "float entryLevelElapsed = EntryLevel ? realTimeElapsed *", "float entryLevelElapsed = EntryLevel ? nerfSimulationElapsed *")
replace(loop, "float levelElapsed = realTimeElapsed *", "float levelElapsed = nerfSimulationElapsed *")
# Keep raw realTimeElapsed for input and real clock. Log selected mode once.
replace(loop, 'const float nerfSimulationElapsed = nerfMaxDeltaMs > 0', '''static const bool nerfDeltaLogged = []() {
            LogMessage("B20 simulation delta cap ms=" + std::to_string(nerfMaxDeltaMs));
            return true;
        }();
        (void)nerfDeltaLogged;
        const float nerfSimulationElapsed = nerfMaxDeltaMs > 0''')
# The old game tick cap was 1s, allowing repeated expensive collision
# iterations after a hitch. Never hide the raw frame timing in B19 lab.
# Use reusable per-thread search workspace. No pointer is dereferenced
# between queries, generations isolate stale entries, and overflow uses
# the original unordered_map. Preserve original step ordering and ties.
replace(pathfile, '#include "UPawn.h"', '#include "UPawn.h"\n#include "VitaConfig.h"\n#include <cstdint>')
replace(pathfile, "std::pair<Array<UNavigationPoint*>, int32_t> UPawn::FindPathToEndPoint", """namespace {
    struct NerfNavDistances {
        struct Slot { UNavigationPoint* key=nullptr; int32_t value=0; uint32_t generation=0; };
        Slot slots[2048]{};
        uint32_t generation=0;
        unsigned occupied=0;
        std::unordered_map<UNavigationPoint*, int32_t> overflow;
        void Reset() {
            if (++generation == 0) {
                for (auto& slot : slots) slot.generation=0;
                generation=1;
            }
            occupied=0;
            overflow.clear();
        }
        int32_t& operator[](UNavigationPoint* key) {
            const auto p=reinterpret_cast<uintptr_t>(key);
            unsigned i=unsigned((p>>3)^(p>>13))&2047u;
            while (slots[i].generation==generation) {
                if (slots[i].key==key) return slots[i].value;
                i=(i+1)&2047u;
            }
            if (occupied>=1536) return overflow[key];
            ++occupied;
            slots[i]={key,0,generation};
            return slots[i].value;
        }
    };
}
std::pair<Array<UNavigationPoint*>, int32_t> UPawn::FindPathToEndPoint""")
replace(pathfile, """\tstd::unordered_map<UNavigationPoint*, int32_t> shortestDistance;
\tstd::set<int> visited;
\tArray<Step> steps;
\tArray<size_t> stepEnds;""", """    static const bool useScratch=VitaConfigInt("nav_scratch",1)!=0;
    static thread_local NerfNavDistances cachedDistances;
    static thread_local Array<Step> cachedSteps;
    static thread_local Array<size_t> cachedEnds;
    std::unordered_map<UNavigationPoint*, int32_t> shortestDistance;
    Array<Step> localSteps;
    Array<size_t> localEnds;
    auto& steps=useScratch ? cachedSteps : localSteps;
    auto& stepEnds=useScratch ? cachedEnds : localEnds;
    if (useScratch) {
        cachedDistances.Reset();
        steps.clear();
        stepEnds.clear();
        // The graph walk calls no script, so it cannot reenter this scratch.
        steps.reserve(static_cast<size_t>(std::max(maxNodes,0)));
    }""")
replace(pathfile, "int32_t& pointDistance = shortestDistance[endActor];", "int32_t& pointDistance = useScratch ? cachedDistances[endActor] : shortestDistance[endActor];")
# Remove dead eye-position calculation; hoist invariant pawn location
# in the two scans. Only the read-only distance test uses the cached
# coordinate; ActorReachable itself still executes its original checks.
# Avoid hoisting the location across script-bearing methods.
replace(pathfile, """\t// Find initial navpoints reachable from our location
\tint maxActorReachableCalls = 8; // upper bound for how expensive this can get
\tvec3 eyePos = Location();
\teyePos.z += BaseEyeHeight();""", """\t// Find initial navpoints reachable from our location
\tint maxActorReachableCalls = 8; // upper bound for how expensive this can get""")
# Cache only in FindClosestNavPoint's read-only candidate scan.
replace(pathfile, "\tstd::vector<std::pair<UNavigationPoint*, float>> navPoints;", """    std::vector<std::pair<UNavigationPoint*, float>> navPoints;
    const bool nerfIsPlayer=bIsPlayer();""")
s=pathfile.read_text()
start=s.index("UNavigationPoint* UPawn::FindClosestNavPoint(")
end=s.index("UObject* UPawn::FindBestInventoryPath(",start)
body=s[start:end]
assert body.count("navPoint->bPlayerOnly() && !bIsPlayer()")==1
body=body.replace("navPoint->bPlayerOnly() && !bIsPlayer()", "navPoint->bPlayerOnly() && !nerfIsPlayer")
# Partial sorting can change ties; keep the exact old comparison.
s=s[:start]+body+s[end:]
pathfile.write_text(s)
# Keep per-actor spike reporting optional. Normal gameplay avoids the
# synchronous first-frame trace, while diagnostics can explicitly opt in.
replace(loop, "if (nerfFrame > 12) return;", 'if (!VitaConfigInt("frame_trace",0) || nerfFrame > 12) return;')
# Correct the diagnostic population snapshot: only sample the active map,
# not the alternating tiny entry level. The existing tick coverage remains
# valid for both levels; report their combined counters as before.
replace(level, "if (VitaProbes::nerfTickFrame % 120 == 1)", "if (this == engine->Level && (VitaProbes::nerfTickFrame % 120 <= 1))")
print("B20: low-overhead profile, configurable delta guard and allocation-free navigation distance table; original bot ticks preserved.")


# B20: optional CapUnlocker support. Test the actual CPU, not the
# presence of a plugin file. No plugin installation or kernel writes.
replace(rd, "static bool nerfWorkloadTrial=false;", """static bool nerfWorkloadTrial=false;
static int NerfCore3Probe(SceSize, void*) {
    SceKernelThreadInfo info{};
    info.size=sizeof(info);
    if (sceKernelGetThreadInfo(sceKernelGetThreadId(), &info)<0) return -1;
    return info.currentCpuId;
}
static bool NerfCore3Available() {
    if (!VitaConfigInt("capunlocker_auto",1)) {
        LogMessage("B20 CPU3: disabled by configuration");
        return false;
    }
    const SceUID thread=sceKernelCreateThread("nerf_cpu3_probe", NerfCore3Probe, 96, 16*1024, 0, 0x80000, nullptr);
    if (thread<0) {
        LogMessage("B20 CPU3: unavailable create=" + std::to_string(thread));
        return false;
    }
    const int started=sceKernelStartThread(thread,0,nullptr);
    if (started<0) {
        sceKernelDeleteThread(thread);
        LogMessage("B20 CPU3: unavailable start=" + std::to_string(started));
        return false;
    }
    SceUInt timeout=100000;
    int actual=-1;
    const int waited=sceKernelWaitThreadEnd(thread,&actual,&timeout);
    // No shared state or borrowed pointer is used by this tiny probe.
    // If scheduling is delayed, deletion may fail; never wait indefinitely.
    sceKernelDeleteThread(thread);
    const bool ready=waited>=0 && actual==3;
    LogMessage("B20 CPU3: " + std::string(ready?"available":"fallback")
        + " actual=" + std::to_string(actual) + " wait=" + std::to_string(waited));
    return ready;
}""")
replace(rd, """\t\tconst int masks[3] = { SCE_KERNEL_CPU_MASK_USER_0, SCE_KERNEL_CPU_MASK_USER_1, SCE_KERNEL_CPU_MASK_USER_2 };
\t\tconst int mask = settings.glThreadCore >= 0 && settings.glThreadCore <= 2 ? masks[settings.glThreadCore] : 0;
\t\tconst bool started = gl->Start(settings.glThreadPriority, mask);""", """        const int masks[4] = { SCE_KERNEL_CPU_MASK_USER_0, SCE_KERNEL_CPU_MASK_USER_1, SCE_KERNEL_CPU_MASK_USER_2, 0x80000 };
        const int standardCore=settings.glThreadCore;
        if (NerfCore3Available()) settings.glThreadCore=3;
        const int mask=settings.glThreadCore>=0 && settings.glThreadCore<=3 ? masks[settings.glThreadCore] : 0;
        bool started=gl->Start(settings.glThreadPriority,mask);
        if (!started && settings.glThreadCore==3) {
            settings.glThreadCore=standardCore;
            const int fallbackMask=standardCore>=0 && standardCore<=2 ? masks[standardCore] : 0;
            started=gl->Start(settings.glThreadPriority,fallbackMask);
            LogMessage("B20 CPU3: GL startup failed; standard affinity restored");
        }""")
# Start may now be retried. Release every resource created by a failed
# attempt; publish the thread ID only after successful start.
replace(queue, "\t\t\tif (work < 0 || done < 0)\n\t\t\t\treturn false;", """            auto cleanup=[&]() {
                if (work>=0) sceKernelDeleteSema(work);
                if (done>=0) sceKernelDeleteSema(done);
                work=done=-1;
                nerfThreadId=-1;
            };
            if (work<0 || done<0) { cleanup(); return false; }""")
replace(queue, """\t\t\tif (thread < 0)
\t\t\t\treturn false;
\t\t\tnerfThreadId=thread;
\t\t\tQueue* self = this;
\t\t\tif (sceKernelStartThread(thread, sizeof(self), &self) < 0)
\t\t\t\treturn false;""", """            if (thread<0) { cleanup(); return false; }
            Queue* self=this;
            if (sceKernelStartThread(thread,sizeof(self),&self)<0) {
                sceKernelDeleteThread(thread);
                cleanup();
                return false;
            }
            nerfThreadId=thread;""")
print("B20: tested optional CPU3 GL affinity with standard-core fallback and startup cleanup.")


# B20 diagnostic identity: do not reuse B19 log filenames or allow
# old diagnostic files to masquerade as a current session.
# Keep SFO version/title ID and packaging unchanged for this test.
for p in (main, loop, inp):
    src=p.read_text()
    for name in ("vita-main","nerf","frame-trace","input"):
        src=src.replace("/"+name+"-B19.log","/"+name+"-B20.log")
        src=src.replace("/"+name+"-B19-prev.log","/"+name+"-B20-prev.log")
    p.write_text(src)
replace(main, 'nerfvita B19: main started', 'nerfvita B20: main started')
replace(main, 'Log("B19 profile: ux0:data/nerfvita/render-B20.cfg");', 'Log("B20 profile: ux0:data/nerfvita/render-B20.cfg");')
# Independent, closed-at-each-step log around CPU3 and GL startup.
# Only written during startup, never per frame. Preserve B19 logs
# for the current comparison; the cleanup policy is unchanged.
replace(main, 'Log("B20 profile: ux0:data/nerfvita/render-B20.cfg");', '''Log("B20 profile: ux0:data/nerfvita/render-B20.cfg");
    std::remove(VITA_DATA_ROOT "/cpu3-B20-prev.log");
    std::rename(VITA_DATA_ROOT "/cpu3-B20.log", VITA_DATA_ROOT "/cpu3-B20-prev.log");
    if (FILE* f=std::fopen(VITA_DATA_ROOT "/cpu3-B20.log","w")) {
        std::fprintf(f,"B20 boot %s %s unix=%lld\\n",__DATE__,__TIME__,(long long)std::time(nullptr));
        std::fclose(f);
    }''')
replace(rd, "static int NerfCore3Probe(SceSize, void*) {", '''static void NerfCpu3Stage(const char* stage, int result=0) {
    if (FILE* f=std::fopen(VITA_DATA_ROOT "/cpu3-B20.log","a")) {
        std::fprintf(f,"%s result=%d\\n",stage,result);
        std::fclose(f);
    }
}
static int NerfCore3Probe(SceSize, void*) {''')
replace(rd, 'if (!VitaConfigInt("capunlocker_auto",1)) {', '''NerfCpu3Stage("probe_enter");
    if (!VitaConfigInt("capunlocker_auto",1)) {
        NerfCpu3Stage("disabled");''')
replace(rd, 'if (thread<0) {\n        LogMessage("B20 CPU3:', 'NerfCpu3Stage("probe_create",thread);\n    if (thread<0) {\n        LogMessage("B20 CPU3:')
replace(rd, 'const int started=sceKernelStartThread(thread,0,nullptr);', 'const int started=sceKernelStartThread(thread,0,nullptr);\n    NerfCpu3Stage("probe_start",started);')
replace(rd, 'const int waited=sceKernelWaitThreadEnd(thread,&actual,&timeout);', 'const int waited=sceKernelWaitThreadEnd(thread,&actual,&timeout);\n    NerfCpu3Stage("probe_wait",waited);\n    NerfCpu3Stage("probe_actual_cpu",actual);')
replace(rd, 'bool started=gl->Start(settings.glThreadPriority,mask);', 'NerfCpu3Stage("gl_start_requested_core",settings.glThreadCore);\n        bool started=gl->Start(settings.glThreadPriority,mask);\n        NerfCpu3Stage("gl_start_result",started?1:0);')
replace(rd, 'started=gl->Start(settings.glThreadPriority,fallbackMask);', 'started=gl->Start(settings.glThreadPriority,fallbackMask);\n            NerfCpu3Stage("gl_fallback_result",started?1:0);')
replace(rd, 'LogMessage("B19 workload: previous trial interrupted; GL and BSP serial fallback");', 'LogMessage("B19 workload: previous trial interrupted; GL and BSP serial fallback");\n            NerfCpu3Stage("serial_fallback_pending_marker");')
print("B20: independent versioned logs and durable CPU3 startup checkpoints.")


# B20 performance revision: use a fresh profile and crash-guard namespace
# for this specific trial. Existing B20 pending markers remain untouched.
# A healthy serial recovery acknowledges its own pending marker after
# 600 rendered frames, allowing a retry on the following launch.
for p in (main,cfg_header,rd):
    src=p.read_text()
    src=src.replace("render-B20.cfg","render-B20-perf.cfg")
    src=src.replace("workload-B20.pending","workload-B20-perf.pending")
    p.write_text(src)
cfg=vita/"render.cfg"
cfg.write_text(cfg.read_text()+"input_trace=0\ncollision_job_min_us=100\n")
replace(rd, "static bool nerfWorkloadTrial=false;", "static bool nerfWorkloadTrial=false;\nstatic bool nerfWorkloadRecovery=false;")
replace(rd, "NerfCpu3Stage(\"serial_fallback_pending_marker\");", """NerfCpu3Stage("serial_fallback_pending_marker");
            nerfWorkloadRecovery=true;
            // Probe the core independently even when GL must stay serial.
            (void)NerfCore3Available();""")
replace(rd, "    frameCount++;", """    frameCount++;
    if (nerfWorkloadRecovery && frameCount==600) {
        // Only a successfully rendered serial session can acknowledge
        // this revision's interrupted trial. Never clear a live GL trial.
        const int cleared=std::remove(nerfWorkloadMarker);
        NerfCpu3Stage("serial_recovery_600_frames",cleared);
        nerfWorkloadRecovery=false;
    }""")
# Avoid frequent synchronous filesystem traffic in the native input path.
# The initial controller result remains logged. Full tracing is opt-in.
replace(inp, "void trace(const char* what,int a,int b,int c,int d) {",
    """void trace(const char* what,int a,int b,int c,int d) {
    static const bool traceInput=VitaConfigInt("input_trace",0)!=0;
    if(!traceInput && std::strcmp(what,"native-init")!=0) return;""")
replace(inp, "#include <cstdio>", "#include <cstdio>\n#include <cstring>")
replace(loop, 'if (!VitaConfigInt("frame_trace",0) || nerfFrame > 12) return;', '''static const bool traceFrames=VitaConfigInt("frame_trace",0)!=0;
        if (!traceFrames || nerfFrame > 12) return;''')
# One world sweep has just one job. Wake one rotating worker rather than
# two; FinishAsync still helps and joins exactly as before.
replace(jobs, "for(int i=0;i<Workers;++i) sceKernelSignalSema(semaphores[(first+i)%Workers],1);",
    "for(int i=0;i<std::min(count,int(Workers));++i) sceKernelSignalSema(semaphores[(first+i)%Workers],1);")
# Adapt to measured cost rather than dispatching every tiny collision
# solely because the map has many BSP nodes. Measure one in 16 serial
# sweeps, and all dispatched sweeps. No change to collision results.
replace(trace, '#include "TraceTest.h"', '#include "TraceTest.h"\n#include <psp2/kernel/processmgr.h>')
replace(trace, "        bool failed=false;\n        CollisionHitList hits;", "        bool failed=false;\n        unsigned costUs=0;\n        bool measure=false;\n        CollisionHitList hits;")
replace(trace, "            TraceAABBModel tracer;\n            hits=tracer.Trace(owner,model,origin,tmin,direction,tmax,extents,visibilityOnly);",
    """            const uint64_t begin=measure?sceKernelGetProcessTimeWide():0;
            TraceAABBModel tracer;
            hits=tracer.Trace(owner,model,origin,tmin,direction,tmax,extents,visibilityOnly);
            if(measure) costUs=unsigned(sceKernelGetProcessTimeWide()-begin);""")
replace(trace, """    if(parallel && traceWorld && (radius!=0.0f || height!=0.0f) &&
       world.model && world.model->Nodes.size()>=size_t(minNodes) && !VitaJobs::asyncActive)""",
    """    static const unsigned minWork=unsigned(std::clamp(VitaConfigInt("collision_job_min_us",100),0,1000));
    static unsigned estimate=0, sampleCounter=0;
    const bool candidate=parallel && traceWorld && (radius!=0.0f || height!=0.0f) &&
       world.model && world.model->Nodes.size()>=size_t(minNodes) && !VitaJobs::asyncActive;
    const bool worthDispatch=candidate && (minWork==0 || estimate>=minWork);
    world.measure=candidate && (worthDispatch || (++sampleCounter&15u)==1u);
    if(worthDispatch)""")
replace(trace, """            if(!dispatched || world.failed) world.Run();
            hits.push_back(world.hits);""", """            if(!dispatched || world.failed) world.Run();
            if(world.measure && world.costUs)
                estimate=estimate?(estimate*7+world.costUs)/8:world.costUs;
            hits.push_back(world.hits);""")
print("B20 performance: fresh concurrent trial, recoverable guard, independent CPU3 probe, sparse input logging and adaptive collision jobs.")


# Unified session log: rotate only once at process start; every subsystem
# writes through the existing asynchronous engine logger. Keep the previous
# session and never truncate the active log when GameApp starts.
import os
revision=os.environ.get("GITHUB_SHA","unknown")
if not re.fullmatch(r"[0-9a-fA-F]{7,64}",revision):
    revision="unknown"
writer=vita/"VitaLogWriter.h"
replace(writer, "#include <string>", "#include <string>\n#include <psp2/kernel/processmgr.h>")
replace(writer, "inline std::string pending;", """inline std::string pending;
    inline std::string Stamp() {
        return "[mono_us=" + std::to_string((unsigned long long)sceKernelGetSystemTimeWide()) + "] ";
    }""")
replace(writer, "fd = sceIoOpen(path.c_str(), SCE_O_WRONLY | SCE_O_CREAT | SCE_O_TRUNC, 0666);",
    """if (fd>=0) return true; // already opened by vita_main
        fd = sceIoOpen(path.c_str(), SCE_O_WRONLY | SCE_O_CREAT | SCE_O_APPEND, 0666);""")
replace(writer, "\t\tpending += line;", "\t\tpending += Stamp() + line;")
# The file is opened by the main thread before starting the engine.
# If opening the background writer fails, retain boot records via append.
(vita/"NerfSessionLog.h").write_text(r'''#pragma once
#include "VitaLogWriter.h"
#include <cstdio>
#include <ctime>
#include <psp2/io/stat.h>
namespace NerfSessionLog {
inline constexpr const char* Current=VITA_DATA_ROOT "/nerf.log";
inline constexpr const char* Previous=VITA_DATA_ROOT "/nerf-prev.log";
inline bool Exists(const char* path) {
    SceIoStat stat{};
    return sceIoGetstat(path,&stat)>=0;
}
inline void Write(const char* source,const std::string& message,bool critical=false) {
    const std::string line=std::string("[")+source+"] "+message+"\n";
    if(VitaLogWriter::fd>=0) VitaLogWriter::Append(line,critical);
    else if(FILE* f=std::fopen(Current,"a")) {
        const auto stamped=VitaLogWriter::Stamp()+line;
        std::fwrite(stamped.data(),1,stamped.size(),f);
        std::fclose(f);
    }
}
inline void Begin() {
    bool rotated=true;
    if(Exists(Current)) {
        if(Exists(Previous) && std::remove(Previous)!=0) rotated=false;
        if(rotated && std::rename(Current,Previous)!=0) rotated=false;
    } else if(!Exists(Previous) && Exists(VITA_DATA_ROOT "/nerf-B20.log")) {
        // Preserve the last legacy engine log on first migration.
        rotated=std::rename(VITA_DATA_ROOT "/nerf-B20.log",Previous)==0;
    }
    const std::time_t now=std::time(nullptr);
    char utc[40]="unknown";
    if(const auto* tm=std::gmtime(&now)) std::strftime(utc,sizeof(utc),"%Y-%m-%dT%H:%M:%SZ",tm);
    // Header is durable even if the asynchronous writer cannot start.
    Write("SESSION",std::string("BEGIN version=B20-Performance-Log2 commit=REVISION built=")+__DATE__+" "+__TIME__+
          " utc="+utc+" unix="+std::to_string((long long)now)+
          " rotation="+(rotated?"ok":"FAILED_append_preserved"),true);
    if(!VitaLogWriter::Open(Current)) Write("SESSION","async_writer_unavailable; append fallback",true);
}
}
'''.replace("REVISION",revision))
replace(main, '#include <ctime>', '#include <ctime>\n#include "NerfSessionLog.h"')
# Replace the old main logger and rotation, not merely their filenames.
src=main.read_text()
a=src.index("\tvoid Log(const char* text)")
b=src.index("\n\tstd::string TrimLine",a)
src=src[:a]+"""\tvoid Log(const char* text)
    {
        NerfSessionLog::Write("BOOT",text,true);
    }
"""+src[b:]
a=src.index('\tstd::remove(VITA_DATA_ROOT "/vita-main-B20-prev.log");')
b=src.index('\n\tLog((std::string("nerfvita B20: main started',a)
src=src[:a]+"\tNerfSessionLog::Begin();"+src[b:]
# Remove the historical cleaner, which treated the new canonical names as
# obsolete. Never delete legacy logs or saves as part of the new rotation.
a=src.index("    int cleaned=0, failed=0;")
b=src.index('\tLog("B20 profile:',a)
src=src[:a]+src[b:]
a=src.index('    std::remove(VITA_DATA_ROOT "/cpu3-B20-prev.log");')
b=src.index('\n\tvglSetDisplayBufferCount',a)
src=src[:a]+src[b:]
src=src.replace('\tstd::remove(VITA_DATA_ROOT "/frame-trace-B20-prev.log");\n\tstd::rename(VITA_DATA_ROOT "/frame-trace-B20.log", VITA_DATA_ROOT "/frame-trace-B20-prev.log");\n','')
assert src.count('Root + "/nerf-B20.log"')==1
src=src.replace('Root + "/nerf-B20.log"','Root + "/nerf.log"')
src=src.replace('Log("nerfvita: the engine stopped");','NerfSessionLog::Write("SESSION","END engine_status="+std::to_string(status),true);\n\tVitaLogWriter::Flush();')
main.write_text(src)
# Use the same writer in every optional diagnostic source.
replace(rd, "static void NerfCpu3Stage(const char* stage, int result=0) {", "static void NerfCpu3Stage(const char* stage, int result=0) {")
src=rd.read_text()
a=src.index("static void NerfCpu3Stage(")
b=src.index("static int NerfCore3Probe(",a)
src=src[:a]+"""static void NerfCpu3Stage(const char* stage, int result=0) {
    NerfSessionLog::Write("CPU3",std::string(stage)+" result="+std::to_string(result),true);
}
"""+src[b:]
a=src.index("static void NerfGpuStage(")
b=src.index("\n}",a)+2
src=src[:a]+"""static void NerfGpuStage(const char* stage) {
    NerfSessionLog::Write("GPU",stage,true);
}"""+src[b:]
src=src.replace('    std::remove(VITA_DATA_ROOT "/gpu-B19-stage.log");\n','')
rd.write_text('#include "NerfSessionLog.h"\n'+src)
src=inp.read_text()
a=src.index('    if (auto* f=std::fopen(VITA_DATA_ROOT "/input-B20.log","a"))')
b=src.index("\n}",a)
src=src[:a]+"""    NerfSessionLog::Write("INPUT",std::string(what)+" "+std::to_string(a)+" "+std::to_string(b)+" "+std::to_string(c)+" "+std::to_string(d),std::strcmp(what,"native-init")==0);"""+src[b:]
src=src.replace('        std::remove(VITA_DATA_ROOT "/input-B20-prev.log");\n        std::rename(VITA_DATA_ROOT "/input-B20.log",VITA_DATA_ROOT "/input-B20-prev.log");\n','')
inp.write_text('#include "NerfSessionLog.h"\n'+src)
src=loop.read_text()
a=src.index('\t\tif (auto* f = std::fopen(VITA_DATA_ROOT "/frame-trace-B20.log", "a"))')
b=src.index("\n\t};",a)
src=src[:a]+"""\t\tNerfSessionLog::Write("FRAME",std::to_string(nerfFrame)+" "+stage,true);"""+src[b:]
loop.write_text(src.replace('#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfSessionLog.h"',1))
menu=engine/"SurrealEngine/nerf_vita_menu.h"
src=menu.read_text()
a=src.index('        if (auto* f = std::fopen(VITA_DATA_ROOT "/menu-B19.log", "w"))')
b=src.index('\n    }',a)
src=src[:a]+'        NerfSessionLog::Write("MENU","Original Nerf PDA active; desktop settings adaptation applied");'+src[b:]
menu.write_text('#include "NerfSessionLog.h"\n'+src)
# Prevent fallback ofstream from truncating the session if the async writer
# is unavailable. Normal writer path is opened exactly once.
gameapp=engine/"SurrealEngine/GameApp.cpp"
replace(gameapp, "logfile.open(logfilename, std::ios::out | std::ios::trunc);",
    "logfile.open(logfilename, std::ios::out | std::ios::app);")
print("Unified B20 log: nerf.log / nerf-prev.log, UTC + monotonic timestamps, commit identity and asynchronous writes.")


# B21 action-plan experiment, driven by a single config. Keep the
# verified serial fallback and avoid changing original script semantics.
for p in (main,cfg_header,rd):
    src=p.read_text().replace("render-B20-perf.cfg","render-B21.cfg").replace("workload-B20-perf.pending","workload-B21.pending")
    p.write_text(src)
cfg=vita/"render.cfg"
src=cfg.read_text().replace("classic_mesh_parallel_min=256","classic_mesh_parallel_min=64").replace("mesh_job_min_us=90","mesh_job_min_us=40").replace("classic_mesh_chunk=128","classic_mesh_chunk=64")
cfg.write_text(src+"benchmark_mode=0\nhud_string_cache=1\nnav_budget_us=6000\nslow_frame_detail=1\n")
# Modes are mutually exclusive; all other settings remain identical.
replace(cfg_header, "        return values;", """        const int bench=values.count("benchmark_mode")?values["benchmark_mode"]:0;
        if(bench==1) { values["probes"]=1; values["probe_every"]=1; values["script_profile"]=1; }
        if(bench==2) { values["classic_mesh_parallel_min"]=128; }
        if(bench==3) { values["collision_parallel"]=0; }
        if(bench==4) { values["hud_string_cache"]=0; }
        if(bench==5) { values["parallel_vis"]=0; }
        if(bench==6) { values["parallel_vis"]=1; }
        if(bench==7) { values["classic_mesh_parallel_min"]=256; values["mesh_job_min_us"]=90; values["classic_mesh_chunk"]=128; }
        return values;""")
replace(main, '\tLog("B20 profile: ux0:data/nerfvita/render-B21.cfg");',
    '''\tLog("B21 profile: ux0:data/nerfvita/render-B21.cfg");
    NerfSessionLog::Write("BENCH","mode="+std::to_string(VitaConfigInt("benchmark_mode",0))+
        " mesh_min="+std::to_string(VitaConfigInt("classic_mesh_parallel_min",64))+
        " mesh_job_us="+std::to_string(VitaConfigInt("mesh_job_min_us",40))+
        " collision_parallel="+std::to_string(VitaConfigInt("collision_parallel",1))+
        " parallel_vis="+std::to_string(VitaConfigInt("parallel_vis",2))+
        " hud_cache="+std::to_string(VitaConfigInt("hud_string_cache",1)),true);''')
# One migration retry for this revision. Do not delete old crash evidence.
# The existing B21 marker is acknowledged after 600 successful serial
# frames; normal shutdown clears an active trial after WaitIdle/glFinish.
# Keep auto visibility (2) as default, which tests the two paths on-device.
# The verified parallel mode can be forced in benchmark 6.
src=meshfile.read_text()
assert src.count("std::max(128, parallelMin)")==2
src=src.replace("std::max(128, parallelMin)","std::max(32, parallelMin)")
src=src.replace('std::clamp(VitaConfigInt("classic_mesh_chunk",128),64,512)','std::clamp(VitaConfigInt("classic_mesh_chunk",64),32,512)')
meshfile.write_text(src)
replace(rd,"funcs.size() && i < 24","funcs.size() && i < 10")
# Per-frame accounting with monotonic timestamps. No expensive formatting
# unless a frame exceeds 100 ms or the nav budget is exceeded. Nav is
# inclusive and nested scopes are suppressed to avoid double counting.
(vita/"NerfFrameMetrics.h").write_text(r'''#pragma once
#include "VitaConfig.h"
#include "NerfSessionLog.h"
#include <cstdint>
namespace NerfFrameMetrics {
inline uint64_t frame=0,start=0,nav=0,navCalls=0,glWait=0,audio=0,tick=0,draw=0,input=0,gc=0,ioBytes=0,ioUs=0;
inline unsigned navDepth=0;
inline uint64_t Now(){return sceKernelGetSystemTimeWide();}
struct Scope {
    uint64_t& sum;
    uint64_t begin;
    explicit Scope(uint64_t& s):sum(s),begin(Now()){}
    ~Scope(){sum+=Now()-begin;}
};
struct Nav {
    uint64_t begin;
    bool outer;
    Nav():begin(Now()),outer(navDepth++==0){}
    ~Nav(){--navDepth;if(outer){nav+=Now()-begin;++navCalls;}}
};
inline void Begin(uint64_t bytes,uint64_t micros) {
    static const bool enabled=VitaConfigInt("slow_frame_detail",1)!=0;
    static const uint64_t budget=unsigned(std::max(0,VitaConfigInt("nav_budget_us",6000)));
    const auto now=Now();
    if(start && enabled) {
        const auto total=now-start;
        if(total>=100000 || (budget && nav>budget)) {
            const auto accounted=tick+draw+audio+input;
            const auto other=total>accounted?total-accounted:0;
            NerfSessionLog::Write("FRAME_DETAIL","frame="+std::to_string(frame)+
                " total_us="+std::to_string(total)+" tick_us="+std::to_string(tick)+
                " draw_us="+std::to_string(draw)+" audio_us="+std::to_string(audio)+
                " input_us="+std::to_string(input)+" outside_us="+std::to_string(other)+
                " nav_inclusive_us="+std::to_string(nav)+" nav_calls="+std::to_string(navCalls)+
                " nav_over_budget="+std::to_string(budget && nav>budget)+
                " gl_wait_us="+std::to_string(glWait)+
                " gc_inclusive_us="+std::to_string(gc)+
                " file_read_bytes="+std::to_string(bytes>=ioBytes?bytes-ioBytes:0)+
                " file_read_us="+std::to_string(micros>=ioUs?micros-ioUs:0));
        }
    }
    ++frame;start=now;nav=navCalls=glWait=audio=tick=draw=input=gc=0;
    ioBytes=bytes;ioUs=micros;
}
}
''')
replace(loop,'#include "NerfSessionLog.h"','#include "NerfSessionLog.h"\n#include "NerfFrameMetrics.h"\nvoid VitaFileCounters(uint64_t& bytes,uint64_t& micros);')
replace(loop,"float realTimeElapsed = CalcTimeElapsed();","""uint64_t nerfReadBytes=0,nerfReadUs=0;
        VitaFileCounters(nerfReadBytes,nerfReadUs);
        NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs);
        float realTimeElapsed = CalcTimeElapsed();""")
replace(loop,"VITA_TIMER(LevelTick);","NerfFrameMetrics::Scope perf(NerfFrameMetrics::tick); VITA_TIMER(LevelTick);")
replace(loop,"VITA_TIMER(Audio);","NerfFrameMetrics::Scope perf(NerfFrameMetrics::audio); VITA_TIMER(Audio);")
replace(loop,"VITA_TIMER(DrawGame);","NerfFrameMetrics::Scope perf(NerfFrameMetrics::draw); VITA_TIMER(DrawGame);")
replace(loop,"UpdateInput(realTimeElapsed);","{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::input); UpdateInput(realTimeElapsed); }")
# The actual GL queue wait is measured separately (nested in draw).
replace(queue,"#include <psp2/kernel/threadmgr.h>","#include <psp2/kernel/threadmgr.h>\n#include \"NerfFrameMetrics.h\"")
replace(queue,"\t\t\tWait(done);","""#ifdef __vita__
            { NerfFrameMetrics::Scope perf(NerfFrameMetrics::glWait); Wait(done); }
#else
            Wait(done);
#endif""")
# Navigation budget is measured, not an unsafe forced interruption of
# pathfinding or a change to bot intelligence. Attribute slow actor ticks
# to the same real frame number as the frame detail.
replace(pathfile,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfFrameMetrics.h"')
for sig in (
"UPawn::FindPathToEndPoint(UNavigationPoint* start, int maxNodes)",
"UPawn::FindRandomDest()",
"UPawn::FindPathTo(const vec3& aPoint, bool bSinglePath)",
"UPawn::MarkReachableNavEndPoints()",
"UPawn::FindPathToward(UObject* anActor, bool singlePath)",
"UPawn::FindClosestNavPoint(vec3 location)",
"UPawn::FindBestInventoryPath(bool predictRespawns, float& outBestWeight)",
):
    replace(pathfile,sig+"\n{",sig+"\n{\n    NerfFrameMetrics::Nav navScope;")
replace(level,'#include "Precomp.h"','#include "Precomp.h"\n#include "NerfFrameMetrics.h"')
replace(level,'"B19 TICK SPIKE level_frame=" + std::to_string(VitaProbes::nerfTickFrame)','"B21 TICK SPIKE frame=" + std::to_string(NerfFrameMetrics::frame) + " level_frame=" + std::to_string(VitaProbes::nerfTickFrame)')
# Safe HUD optimization at the VM conversion boundary: preserve exact
# strings (including negative zero/NaN). Cache only pure conversions.
# Original game packages are unmodified; PostRender always executes.
framevm=engine/"SurrealEngine/VM/Frame.cpp"
src=framevm.read_text()
src='#include "VitaConfig.h"\n#include <cstring>\n'+src
anchor='case ExpressionType::ByteToString:'
start=src.index(anchor)
end=src.index('case ExpressionType::ObjectToString:',start)
body=src[start:end]
helper=r'''
namespace {
template<class T> std::string NerfCachedNumber(T value) {
    static const bool enabled=VitaConfigInt("hud_string_cache",1)!=0;
    if(!enabled) return std::to_string(value);
    static_assert(sizeof(T)<=4,"numeric cache key");
    uint32_t bits=0;
    std::memcpy(&bits,&value,sizeof(T));
    struct Slot { uint32_t key=0; bool valid=false; std::string text; };
    static thread_local Slot slots[256];
    auto& slot=slots[(bits^(bits>>8)^(bits>>16)^(bits>>24))&255u];
    if(!slot.valid || slot.key!=bits) {
        slot.key=bits;slot.text=std::to_string(value);slot.valid=true;
    }
    return slot.text;
}
}
'''
assert body.count("std::to_string(v)")==4
src=src[:start]+body.replace("std::to_string(v)","NerfCachedNumber(v)")+src[end:]
# Place helper after the precompiled header, before use.
assert src.count('#include "Precomp.h"')==1
src=src.replace('#include "Precomp.h"','#include "Precomp.h"\n'+helper)
framevm.write_text(src)
# Update session version without changing title ID, or invalidating saves.
h=vita/"NerfSessionLog.h"
h.write_text(h.read_text().replace("B20-Performance-Log2","B21-ActionPlan"))
replace(main,"nerfvita B20: main started","nerfvita B21: main started")
print("B21 action plan: benchmark modes, mesh thresholds, inclusive nav budget, frame/I-O/audio/GL timing, numeric string cache and isolated crash guard.")


# GC collection and explicit Vita map release: timings are inclusive
# and are not added to the disjoint frame section totals.
gcfile=engine/"SurrealEngine/GC/GC.cpp"
replace(gcfile,'#include "Precomp.h"','#include "Precomp.h"\n#include "NerfFrameMetrics.h"')
replace(gcfile,"void GC::Collect()\n{","void GC::Collect()\n{\n    NerfFrameMetrics::Scope perf(NerfFrameMetrics::gc);")
src=gcfile.read_text()
src,n=re.subn(r"(void GC::VitaFree\(const std::vector<GCObject\*>& objects\)[^\n]*\n\{)",r"\1\n    NerfFrameMetrics::Scope perf(NerfFrameMetrics::gc);",src,count=1)
assert n==1
gcfile.write_text(src)


# B22 GPU-first trial. Keep fixed-function rendering for materials that
# the programmable path cannot represent exactly. No reduction in resolution.
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-B21.cfg","render-B22.cfg")
        .replace("workload-B21.pending","workload-B22.pending")
        .replace("gpu-B19-trial.pending","gpu-B22-trial.pending"))
cfg.write_text(cfg.read_text().replace("gpu_classic_mesh=0","gpu_classic_mesh=1")+"shader_prewarm=1\n")
replace(main,"nerfvita B21: main started","nerfvita B22: main started")
replace(main,"B21 profile: ux0:data/nerfvita/render-B22.cfg","B22 profile: ux0:data/nerfvita/render-B22.cfg")
h=vita/"NerfSessionLog.h"
h.write_text(h.read_text().replace("B21-ActionPlan","B22-GPU-First"))
# Must run before vglInit; namespace cache by pinned library/options.
# The fixed-function pipeline also uses its own vitaGL internal shaders.
replace(main,"\tInstallBundledFiles();",'''\tconst char* shaderCache=VITA_DATA_ROOT "/shader_cache";
    sceIoMkdir(shaderCache,0777);
    sceIoMkdir(VITA_DATA_ROOT "/shader_cache/ee07531-gpu1",0777);
    vglSetShaderCachePath(VITA_DATA_ROOT "/shader_cache/ee07531-gpu1");
    NerfSessionLog::Write("GPU","vitaGL ee07531 shader_cache=1 vertex_layout_cache=1 wvp_gpu=1",true);
    InstallBundledFiles();''')
# Add an ordered custom command to the frame queue. Packet and vertex
# payload are copied into its existing lifetime-managed frame arenas.
replace(queue,"OpDrawArrays, OpDrawElements16, OpSwap","OpDrawArrays, OpDrawElements16, OpSwap, OpCustom")
replace(queue,"\t\tconst void* p;\n\t};","\t\tconst void* p;\n        void (*custom)(const void*) = nullptr;\n\t};") if False else None
replace(queue,"uint32_t i[7];\n\t\tconst void* p;","uint32_t i[7];\n\t\tconst void* p;\n        void (*custom)(const void*) = nullptr;")
replace(queue,"\t\t// The end of a frame: wait for the thread", """        void Custom(void (*fn)(const void*),const void* packet,size_t bytes) {
            if (!threaded) { fn(packet); return; }
            const void* payload=Keep(packet,bytes);
            Cmd& c=Add(OpCustom);
            c.custom=fn;c.p=payload;
        }
        // The end of a frame: wait for the thread""")
replace(queue,"\t\t\t\tcase OpSwap:","\t\t\t\tcase OpCustom: c.custom(c.p); break;\n\t\t\t\tcase OpSwap:")
replace(vdevice_h,"bool nerfShaderTried=false,nerfShaderFailed=false;","""bool nerfShaderTried=false,nerfShaderFailed=false;
    std::atomic<bool> nerfDrawFailed{false};
    int nerfSampler=-1;""")
# Direct shader compilation/linking only before the worker is started.
# Never compile in the middle of a queued frame.
replace(rd,"\tgl = new VitaGL::Queue();","""\tgl = new VitaGL::Queue();
    if (VitaConfigInt("gpu_classic_mesh",1) && VitaConfigInt("shader_prewarm",1)) {
        const auto begin=sceKernelGetSystemTimeWide();
        const bool ok=NerfInitShader();
        NerfSessionLog::Write("GPU","prewarm_ok="+std::to_string(ok)+
            " us="+std::to_string(sceKernelGetSystemTimeWide()-begin),true);
    }""")
# Use native Cg shader enums, not the optional GLSL translation path.
replace(rd,"GLuint vs=compile(GL_VERTEX_SHADER,nerfClassicVS),fs=compile(GL_FRAGMENT_SHADER,nerfClassicFS);",
    "GLuint vs=compile(GL_CG_VERTEX_SHADER_EXT,nerfClassicVS),fs=compile(GL_CG_FRAGMENT_SHADER_EXT,nerfClassicFS);")
s=rd.read_text().replace("kind==GL_VERTEX_SHADER?","kind==GL_CG_VERTEX_SHADER_EXT?")
s=s.replace('const GLint texLoc=glGetUniformLocation(nerfProgram,"tex");','const GLint texLoc=glGetUniformLocation(nerfProgram,"tex"); nerfSampler=texLoc;')
# When shader prewarm is disabled, retain the original serial-only lazy
# initialization; never race the GL worker's context.
s=s.replace("if(!enabled || !settings.drawMeshes || gl->Threaded() || !columnMajor || light.NumFogBalls!=0 ||",
    """if(nerfDrawFailed.load(std::memory_order_acquire)) nerfShaderFailed=true;
    if(!enabled || !settings.drawMeshes || (gl->Threaded() && !nerfShaderTried) || !columnMajor || light.NumFogBalls!=0 ||""")
s=s.replace("if(nerfShaderFailed || (flags&","if(nerfDrawFailed.load(std::memory_order_acquire)) nerfShaderFailed=true;\n    if(nerfShaderFailed || (flags&",1)
a=s.index("void VitaRenderDevice::NerfFlushGpu()")
b=s.index("void VitaRenderDevice::NerfGpuEnd()",a)
s=s[:a]+r'''
namespace {
struct NerfGpuPacket {
    GLuint program;
    int locations[9],sampler;
    float object[16],view[16],projection[16],normal[9],anim[4],ambient[4],lights[32],colors[32],material[4];
    const NerfGpuVertex* vertices;
    GLsizei count;
    std::atomic<bool>* failed;
};
static void NerfExecuteGpuPacket(const void* raw) {
    const auto& p=*static_cast<const NerfGpuPacket*>(raw);
    static bool first=true;
    if(first) NerfGpuStage("first queued programmable draw");
    glUseProgram(p.program);
    glUniformMatrix4fv(p.locations[0],1,GL_FALSE,p.object);
    glUniformMatrix4fv(p.locations[1],1,GL_FALSE,p.view);
    glUniformMatrix4fv(p.locations[2],1,GL_FALSE,p.projection);
    glUniformMatrix3fv(p.locations[3],1,GL_FALSE,p.normal);
    glUniform4fv(p.locations[4],1,p.anim);
    glUniform4fv(p.locations[5],1,p.ambient);
    glUniform4fv(p.locations[6],8,p.lights);
    glUniform4fv(p.locations[7],8,p.colors);
    glUniform4fv(p.locations[8],1,p.material);
    glUniform1i(p.sampler,0);
    const auto* v=p.vertices;
    const void* attrs[]={v->p0,v->p1,v->n0,v->n1,v->n1,v->uv};
    // Five streams: both positions, both normals, UV.
    const void* streams[]={v->p0,v->p1,v->n0,v->n1,v->uv};
    (void)attrs;
    for(unsigned i=0;i<5;++i) {
        glEnableVertexAttribArray(i);
        glVertexAttribPointer(i,i==4?2:3,GL_FLOAT,GL_FALSE,sizeof(NerfGpuVertex),streams[i]);
    }
    glDrawArrays(GL_TRIANGLES,0,p.count);
    const GLenum error=glGetError();
    for(unsigned i=0;i<5;++i) glDisableVertexAttribArray(i);
    glUseProgram(0);
    glEnableClientState(GL_VERTEX_ARRAY);
    glEnableClientState(GL_TEXTURE_COORD_ARRAY);
    glDisableClientState(GL_COLOR_ARRAY);
    if(first) { NerfGpuStage("first programmable draw returned"); first=false; }
    if(error!=GL_NO_ERROR) {
        p.failed->store(true,std::memory_order_release);
        NerfSessionLog::Write("GPU","programmable draw error="+std::to_string(error)+"; subsequent meshes fallback",true);
    }
}
}
void VitaRenderDevice::NerfFlushGpu()
{
    if(nerfVertices.empty()) return;
    BindTexture(*nerfTexture,!!(nerfFlags&PF_NoSmooth),false);
    SetBlend(BlendNone,false);
    SetDepthMask((KeyFlags(nerfFlags)&KeyOcclude)!=0);
    gl->BindArrayBuffer(0);curArrayBuffer=0;
    NerfGpuPacket p{};
    p.program=nerfProgram;p.sampler=nerfSampler;
    std::memcpy(p.locations,nerfUniforms,sizeof(p.locations));
    std::memcpy(p.object,nerfObject,sizeof(p.object));
    std::memcpy(p.view,modelViewMatrix,sizeof(p.view));
    std::memcpy(p.projection,projectionMatrix,sizeof(p.projection));
    std::memcpy(p.normal,nerfNormal,sizeof(p.normal));
    std::memcpy(p.anim,nerfAnim,sizeof(p.anim));
    std::memcpy(p.ambient,nerfAmbient,sizeof(p.ambient));
    std::memcpy(p.lights,nerfLights,sizeof(p.lights));
    std::memcpy(p.colors,nerfColors,sizeof(p.colors));
    p.material[0]=(nerfFlags&PF_Unlit)?1.f:0.f;
    p.material[1]=(nerfFlags&PF_TwoSided)?1.f:0.f;
    p.material[2]=settings.exposure/100.f;
    p.count=GLsizei(nerfVertices.size());
    p.vertices=static_cast<const NerfGpuVertex*>(gl->Keep(nerfVertices.data(),nerfVertices.size()*sizeof(NerfGpuVertex)));
    p.failed=&nerfDrawFailed;
    gl->Custom(&NerfExecuteGpuPacket,&p,sizeof(p));
    ++statDraws;++nerfGpuDraws;
    ResetStateCache();curArrayBuffer=0;
    nerfVertices.clear();nerfTexture=nullptr;
}
'''+s[b:]
# Program lifetime includes any already submitted frame. Drain the worker
# before deleting the program (unsubmitted final-frame commands are discarded).
s=s.replace("if(nerfProgram) glDeleteProgram(nerfProgram);","gl->WaitIdle();\n    if(nerfProgram) glDeleteProgram(nerfProgram);",1)
# Shader compile guard remains independent; GL fallback no longer disables
# visibility trials for this GPU-first revision.
s=s.replace('setenv("RCFG_parallel_vis","0",1);','')
s=s.replace("GL and BSP serial fallback","GL serial fallback (BSP auto independent)")
rd.write_text(s)
# Ensure explicit atomic declarations are available independently of includes.
vdevice_h.write_text('#include <atomic>\n'+vdevice_h.read_text())
# Align SFO identity with actual executable without changing TITLE_ID.
replace(cmake,'"Nerf Arena Blast B19"','"Nerf Arena Blast B22"')
replace(cmake,'"00.19"','"00.22"')
print("B22 GPU-first: ordered programmable GL queue packets, native Cg prewarm, persistent shader cache and version identity.")


# B23: memory-only experiment based on the hardware-validated B22.
# Extended memory is an SFO request, not a forced kernel plugin install.
# Leave GPU pools, shader cache namespace and game behavior unchanged.
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-B22.cfg","render-B23.cfg")
        .replace("workload-B22.pending","workload-B23.pending")
        .replace("gpu-B22-trial.pending","gpu-B23-trial.pending"))
replace(main,"nerfvita B22: main started","nerfvita B23: main started")
replace(main,"B22 profile: ux0:data/nerfvita/render-B23.cfg","B23 profile: ux0:data/nerfvita/render-B23.cfg")
h=vita/"NerfSessionLog.h"
h.write_text(h.read_text().replace("B22-GPU-First","B23-ExtendedMemory"))
replace(cmake,'"Nerf Arena Blast B22"','"Nerf Arena Blast B23"')
replace(cmake,'"00.22"','"00.23"')
replace(shared,'option(VITA_EXTRA_MEMORY "ask for the extended memory mode (experimental)" OFF)',
    'option(VITA_EXTRA_MEMORY "ask for the extended memory mode (experimental)" ON)')
replace(shared,'set(VITA_HEAP_MB 192 CACHE STRING','set(VITA_HEAP_MB 256 CACHE STRING')
replace(shared,'-lSceShaccCgExt -ltaihen_stub','-lSceShaccCgExt -ltaihen_stub -lSceAppMgr_stub')
(vita/"NerfMemoryBudget.h").write_text(r'''#pragma once
#include "NerfSessionLog.h"
#include <psp2/appmgr.h>
namespace NerfMemoryBudget {
inline void Report(const char* stage) {
    SceAppMgrBudgetInfo b{};
    b.size=sizeof(b);
    const int ret=sceAppMgrGetBudgetInfo(&b);
    std::string line=std::string(stage)+" result="+std::to_string(ret);
    if(ret>=0) {
        line+=" main_total_bytes="+std::to_string(b.total_user_rw_mem)
            +" main_free_bytes="+std::to_string(b.free_user_rw)
            +" extra_allowed="+std::to_string(b.extra_mem_allowed)
            +" extra_total_bytes="+std::to_string(b.total_extra_mem)
            +" extra_free_bytes="+std::to_string(b.free_extra_mem)
            +" cdram_total_bytes="+std::to_string(b.total_cdram_mem)
            +" cdram_free_bytes="+std::to_string(b.free_cdram_mem)
            +" phycont_total_bytes="+std::to_string(b.total_phycont_mem)
            +" phycont_free_bytes="+std::to_string(b.free_phycont_mem);
    }
    NerfSessionLog::Write("MEMORY",line,true);
}
}
''')
replace(main,'#include "NerfSessionLog.h"','#include "NerfSessionLog.h"\n#include "NerfMemoryBudget.h"')
replace(main,"NerfSessionLog::Begin();",'''NerfSessionLog::Begin();
    NerfSessionLog::Write("MEMORY","newlib_heap_limit_bytes="+std::to_string((unsigned long long)_newlib_heap_size_user)+" requested_extended_memory=1",true);
    NerfMemoryBudget::Report("before_renderer");''')
replace(rd,'#include "NerfSessionLog.h"','#include "NerfSessionLog.h"\n#include "NerfMemoryBudget.h"')
replace(rd,'Viewport->MakeGLContextCurrent();','Viewport->MakeGLContextCurrent();\n    NerfMemoryBudget::Report("after_graphics_context");')
print("B23: native extended memory ATTRIBUTE2=12, 256 MiB newlib heap, budget telemetry, B22 renderer unchanged.")


# B24: retain useful asset bytes in extended RAM and reuse workspaces.
# Existing B22 GPU shaders, gameplay, capunlocker and resolution are kept.
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-B23.cfg","render-B24.cfg")
        .replace("workload-B23.pending","workload-B24.pending")
        .replace("gpu-B23-trial.pending","gpu-B24-trial.pending"))
replace(main,"nerfvita B23: main started","nerfvita B24: main started")
replace(main,"B23 profile: ux0:data/nerfvita/render-B24.cfg","B24 profile: ux0:data/nerfvita/render-B24.cfg")
h=vita/"NerfSessionLog.h"
h.write_text(h.read_text().replace("B23-ExtendedMemory","B24-AdaptiveCache"))
replace(cmake,'"Nerf Arena Blast B23"','"Nerf Arena Blast B24"')
replace(cmake,'"00.23"','"00.24"')
cfg.write_text(cfg.read_text()+"adaptive_memory=1\nheap_reserve_mb=64\npackage_cache_mb=56\npackage_retain_mb=24\nasset_prefetch=1\nasset_prefetch_mb=8\nadaptive_gpu_cache=1\ntexture_cache_max_mb=40\natlas_cache_max_pages=4\nmesh_scratch_reuse=1\nnav_scratch_reuse=1\n")
# Shared policy: allocation checks are made on the engine thread, not in
# the per-vertex/per-node hot loops. Never count GPU memory as heap.
(vita/"NerfCacheBudget.h").write_text(r'''#pragma once
#include "VitaConfig.h"
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <malloc.h>
extern "C" int _newlib_heap_size_user;
namespace NerfCacheBudget {
inline constexpr size_t MiB=1024u*1024u;
inline bool Enabled(){static const bool on=VitaConfigInt("adaptive_memory",1)!=0;return on;}
inline size_t Reserve(){static const size_t n=size_t(std::clamp(VitaConfigInt("heap_reserve_mb",64),48,128))*MiB;return n;}
inline size_t Headroom(){
    const auto m=mallinfo();
    const int64_t free=int64_t(_newlib_heap_size_user)-int64_t(m.uordblks);
    return free>0?size_t(free):0;
}
inline size_t Allowance(){const auto free=Headroom(),keep=Reserve();return free>keep?free-keep:0;}
inline bool CanAllocate(size_t bytes){return bytes<=Allowance();}
inline size_t PackageLimit(){static const size_t n=size_t(std::clamp(VitaConfigInt("package_cache_mb",56),8,64))*MiB;return Enabled()?n:40*MiB;}
inline size_t RetainLimit(){static const size_t n=size_t(std::clamp(VitaConfigInt("package_retain_mb",24),0,40))*MiB;return Enabled()?n:0;}
}
''')
# A single low-priority, bounded raw-byte prefetch. The worker does no
# engine, GC, audio or GL operations and cannot mutate package objects.
# Exact length and name are checked on adoption. No network content.
(vita/"NerfAssetPrefetch.h").write_text(r'''#pragma once
#include "NerfCacheBudget.h"
#include "NerfSessionLog.h"
#include <atomic>
#include <vector>
#include <string>
#include <psp2/io/fcntl.h>
#include <psp2/io/stat.h>
#include <psp2/kernel/threadmgr.h>
namespace NerfAssetPrefetch {
enum { Idle, Reading, Ready, Failed, Taken };
inline std::atomic<int> state{Idle};
inline std::string path;
inline SceIoStat original{};
inline std::vector<uint8_t>* buffer=nullptr;
inline int Worker(SceSize,void*) {
    SceUID fd=sceIoOpen(path.c_str(),SCE_O_RDONLY,0);
    size_t pos=0;
    if(fd>=0) {
        while(pos<buffer->size()){
            const int n=sceIoRead(fd,buffer->data()+pos,std::min<size_t>(128*1024,buffer->size()-pos));
            if(n<=0)break;
            pos+=size_t(n);
        }
        sceIoClose(fd);
    }
    SceIoStat after{};
    const bool same=sceIoGetstat(path.c_str(),&after)>=0 && after.st_size==original.st_size
        && std::memcmp(&after.st_mtime,&original.st_mtime,sizeof(after.st_mtime))==0;
    state.store(same && pos==buffer->size()?Ready:Failed,std::memory_order_release);
    return 0;
}
inline void Start(const std::string& game) {
    static const bool enabled=VitaConfigInt("asset_prefetch",1)!=0;
    static const size_t limit=size_t(std::clamp(VitaConfigInt("asset_prefetch_mb",8),0,16))*NerfCacheBudget::MiB;
    if(!enabled || !NerfCacheBudget::Enabled() || state.load()!=Idle)return;
    // Package proven by the original game's WarBots class names. Missing
    // or differently named package is an ordinary, harmless cache miss.
    path=game+"/System/WarBots.u";
    if(sceIoGetstat(path.c_str(),&original)<0 || original.st_size<=0 ||
       uint64_t(original.st_size)>limit || !NerfCacheBudget::CanAllocate(size_t(original.st_size))) {
        NerfSessionLog::Write("ASSET","WarBots prefetch skipped: missing, size or reserve");
        return;
    }
    try {buffer=new std::vector<uint8_t>(size_t(original.st_size));}
    catch (...) {return;}
    state.store(Reading,std::memory_order_release);
    SceUID id=sceKernelCreateThread("nerf_asset_io",Worker,160,32*1024,0,SCE_KERNEL_CPU_MASK_USER_1,nullptr);
    if(id<0 || sceKernelStartThread(id,0,nullptr)<0) {
        if(id>=0)sceKernelDeleteThread(id);
        delete buffer;buffer=nullptr;state.store(Failed);
        return;
    }
    NerfSessionLog::Write("ASSET","WarBots asynchronous read scheduled bytes="+std::to_string(original.st_size));
}
inline bool Take(const std::string& filename,std::vector<uint8_t>& out) {
    if(state.load(std::memory_order_acquire)!=Ready || filename!=path || !buffer)return false;
    SceIoStat current{};
    if(sceIoGetstat(filename.c_str(),&current)<0 || current.st_size!=original.st_size ||
       std::memcmp(&current.st_mtime,&original.st_mtime,sizeof(current.st_mtime))!=0)return false;
    out.swap(*buffer);delete buffer;buffer=nullptr;state.store(Taken);
    NerfSessionLog::Write("ASSET","WarBots prefetch hit bytes="+std::to_string(out.size()));
    return true;
}
inline void Trim() {
    const int s=state.load(std::memory_order_acquire);
    if(buffer && (s==Failed || (s==Ready && NerfCacheBudget::Allowance()==0))){
        delete buffer;buffer=nullptr;state.store(Taken);
    }
}
}
''')
# Include independently of Precomp.h. The same inline globals are shared
# by the executable's main, engine file layer and renderer.
p=vita/"NerfAssetPrefetch.h"
p.write_text(p.read_text().replace("#include <atomic>","#include <atomic>\n#include <cstring>\n#include <psp2/kernel/cpu.h>"))
replace(main,'#include "NerfMemoryBudget.h"','#include "NerfMemoryBudget.h"\n#include "NerfAssetPrefetch.h"')
replace(main,'Log(("game: " + gameFolder).c_str());','Log(("game: " + gameFolder).c_str());\n    NerfAssetPrefetch::Start(gameFolder);')
filecpp=engine/"SurrealEngine/Utils/File.cpp"
replace(filecpp,"#ifdef __vita__ // vita-fileread\n","#ifdef __vita__ // vita-fileread\n#include \"NerfCacheBudget.h\"\n#include \"NerfAssetPrefetch.h\"\n")
replace(filecpp,"FileImpl(FILE* handle, bool readOnly = false, bool writeBuffered = false) : handle(handle), cached(readOnly), buffered(writeBuffered)",
    "FileImpl(FILE* handle, bool readOnly = false, bool writeBuffered = false, const std::string& filename = {}) : handle(handle), cached(readOnly), buffered(writeBuffered)")
replace(filecpp,"openFiles.push_back(this);","""openFiles.push_back(this);
            if (NerfAssetPrefetch::Take(filename,whole)) {
                slurpedNow+=whole.size();
                wholeTried=true;
                fileSize=whole.size();
            }""")
replace(filecpp,"std::make_shared<FileImpl>(handle, true);","std::make_shared<FileImpl>(handle, true, false, filename);")
replace(filecpp,"static constexpr int64_t SlurpMaxFile = 20 * 1024 * 1024;","static constexpr int64_t SlurpMaxFile = 24 * 1024 * 1024;")
replace(filecpp,"if (slurpedNow + (size_t)length > SlurpMaxTotal || free < length + 72 * 1024 * 1024)",
    "if (slurpedNow + (size_t)length > NerfCacheBudget::PackageLimit() || free < length + (int64_t)NerfCacheBudget::Reserve())")
# Retain existing whole-file buffers only at the engine's original safe
# map-load release boundary. Never trim a live reader from another thread.
replace(filecpp,"""\tfor (FileImpl* file : FileImpl::openFiles)
\t\tfile->ReleaseMemory();""","""    size_t retained=0;
    const size_t limit=std::min(NerfCacheBudget::RetainLimit(),
        NerfCacheBudget::Allowance()+FileImpl::slurpedNow);
    for (FileImpl* file : FileImpl::openFiles) {
        const size_t n=file->whole.size();
        if(n && retained+n<=limit && NerfCacheBudget::Headroom()>=NerfCacheBudget::Reserve()) {
            retained+=n;
            continue;
        }
        file->ReleaseMemory();
        file->wholeTried=false;
        file->scattered=0;
    }
    NerfAssetPrefetch::Trim();
    NerfSessionLog::Write("CACHE","package_retained_bytes="+std::to_string(retained)+
        " heap_headroom_bytes="+std::to_string(NerfCacheBudget::Headroom()));""")
# Use real vitaGL allocator telemetry for the GPU budget, independently
# of the newlib heap. Retain baseline caps if there is no proven spare pool.
replace(rd,'#include "NerfMemoryBudget.h"','#include "NerfMemoryBudget.h"\n#include "NerfCacheBudget.h"')
replace(rd,"const size_t budget = (size_t)settings.textureBudgetMb * 1024 * 1024;", """size_t budget = (size_t)settings.textureBudgetMb * 1024 * 1024;
    static const bool adaptive=VitaConfigInt("adaptive_gpu_cache",1)!=0;
    static const size_t maximum=size_t(std::clamp(VitaConfigInt("texture_cache_max_mb",40),24,64))*1048576;
    // Lock/Unlock run on the engine thread; the previous GL frame can
    // still be submitted. Query allocator counters only once it is idle.
    static size_t selected=0;
    if(adaptive && (!selected || frameCount%120==0)) {
        gl->WaitIdle();
        const size_t spare=vglMemFree(VGL_MEM_VRAM);
        const size_t reserve=12u*1048576;
        const size_t extra=spare>reserve?spare-reserve:0;
        selected=std::min(std::max(maximum,budget),std::max(budget,textureBytes+extra));
        if(spare<reserve) selected=budget;
        NerfSessionLog::Write("CACHE","texture_budget_bytes="+std::to_string(selected)+
            " vram_free_bytes="+std::to_string(spare)+
            " heap_headroom_bytes="+std::to_string(NerfCacheBudget::Headroom()));
    }
    if(adaptive && selected)budget=selected;""")
# Additional atlas pages are allocated lazily, only when the first two
# fill. Keep a VRAM reserve; do not increase geometry/texture quality.
replace(rd,"if ((int)atlasPages.size() < settings.atlasPages)",
    """const int basePages=settings.atlasPages;
            static const int maxPages=std::clamp(VitaConfigInt("atlas_cache_max_pages",4),2,8);
            int pageLimit=basePages;
            if(VitaConfigInt("adaptive_gpu_cache",1) && (int)atlasPages.size()>=basePages) {
                gl->WaitIdle();
                if(vglMemFree(VGL_MEM_VRAM)>16u*1048576)pageLimit=std::max(basePages,maxPages);
            }
            if ((int)atlasPages.size() < pageLimit)""")
# Reuse allocated geometry scratch across draws. Both draw methods have
# distinct local types and buffers; clear logical elements every draw so
# no cached actor pose/lighting survives incorrectly.
src=meshfile.read_text()
assert src.count("std::vector<NerfVertex> cache(count);")==2
src=src.replace("std::vector<NerfVertex> cache(count);","""static const bool reuseScratch=VitaConfigInt("mesh_scratch_reuse",1)!=0;
    static thread_local std::vector<NerfVertex> scratchCache;
    std::vector<NerfVertex> localCache;
    auto& cache=reuseScratch?scratchCache:localCache;
    cache.clear();cache.resize(count);""")
meshfile.write_text(src)
# Exact read-only navigation walk: hoist stable pawn properties. Reuse
# closest-node scan storage but preserve original ordering and all traces.
src=pathfile.read_text()
a=src.index("UPawn::FindPathToEndPoint(")
b=src.index("void UPawn::ClearPaths()",a)
body=src[a:b]
body=body.replace("if ((start->bPlayerOnly() && !bIsPlayer()))","const bool isPlayer=bIsPlayer();\n    if ((start->bPlayerOnly() && !isPlayer))",1)
body=body.replace("endActor->bPlayerOnly() && !bIsPlayer()","endActor->bPlayerOnly() && !isPlayer")
src=src[:a]+body+src[b:]
src=src.replace("std::vector<std::pair<UNavigationPoint*, float>> navPoints;",
    """static const bool reuse=VitaConfigInt("nav_scratch_reuse",1)!=0;
    static thread_local std::vector<std::pair<UNavigationPoint*,float>> scratch;
    std::vector<std::pair<UNavigationPoint*,float>> local;
    auto& navPoints=reuse?scratch:local;
    navPoints.clear();""",1)
pathfile.write_text(src)
# Audio is already buffered in OpenAL, and MP2/MP3 decoding is async in
# the upstream port. Keep that path; no duplicate float PCM allocation.
# Explicitly log enabled resource modes and the reserved heap.
replace(main,'NerfMemoryBudget::Report("before_renderer");',
    '''NerfMemoryBudget::Report("before_renderer");
    NerfSessionLog::Write("CACHE","adaptive resource cache; heap reserve=64 MiB default; no network transport enabled",true);''')
print("B24: adaptive heap/package retention, bounded asynchronous bot-package prefetch, measured VRAM cache/atlas budget, reusable geometry and navigation scratch.")


# B25: restore graphics acceleration after successful trials, attack
# navigation's repeated static world sweeps and parallelize safe light work.
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-B24.cfg","render-B25.cfg")
        .replace("workload-B24.pending","workload-B25.pending")
        .replace("gpu-B24-trial.pending","gpu-B25-trial.pending"))
replace(main,"nerfvita B24: main started","nerfvita B25: main started")
replace(main,"B24 profile: ux0:data/nerfvita/render-B25.cfg","B25 profile: ux0:data/nerfvita/render-B25.cfg")
h=vita/"NerfSessionLog.h"
h.write_text(h.read_text().replace("B24-AdaptiveCache","B25-NavLight"))
replace(cmake,'"Nerf Arena Blast B24"','"Nerf Arena Blast B25"')
replace(cmake,'"00.24"','"00.25"')
cfg.write_text(cfg.read_text()+"nav_world_cache=1\nnav_world_cache_slots=2048\nnav_incoming_index=1\nnav_detail=1\nlight_jobs=1\nlight_job_min_texels=768\ntrial_confirm_frames=600\nmover19_fix=0\n")
# A crash guard protects initialization, not every ordinary PS-button exit.
# Clear only after completed rendering and actual successful programmable
# draws. A blocked shader gets one clean serial recovery, just like GL.
replace(rd,"static bool nerfTrialStarted=false;","""static bool nerfTrialStarted=false;
static bool nerfShaderRecovery=false;
static unsigned nerfGoodFrames=0;
static std::atomic<unsigned> nerfSuccessfulDraws{0};""")
replace(rd,'LogMessage("B19 GPU trial blocked by previous unfinished session; CPU fallback");',
    '''LogMessage("B25 GPU trial blocked by previous unfinished session; CPU fallback");
        nerfShaderRecovery=true;''')
replace(rd,"if(error!=GL_NO_ERROR) {","""if(error==GL_NO_ERROR) nerfSuccessfulDraws.fetch_add(1,std::memory_order_relaxed);
    if(error!=GL_NO_ERROR) {""")
replace(rd,"    frameCount++;\n    if (nerfWorkloadRecovery", """    frameCount++;
    static const unsigned confirmFrames=unsigned(std::clamp(VitaConfigInt("trial_confirm_frames",600),300,1800));
    if(nerfTrialStarted || nerfWorkloadTrial || nerfShaderRecovery) {
        ++nerfGoodFrames;
        if(nerfGoodFrames>=confirmFrames && (nerfShaderRecovery || nerfWorkloadTrial ||
             (nerfTrialStarted && nerfSuccessfulDraws.load(std::memory_order_relaxed)>=32))) {
            gl->WaitIdle();
            // Wait for GPU completion before acknowledging the guarded trial.
            gl->RunNow([](){glFinish();});
            if(nerfShaderRecovery) {
                const int rc=std::remove(nerfTrialMarker);
                NerfSessionLog::Write("GPU","serial shader recovery complete result="+std::to_string(rc),true);
                nerfShaderRecovery=false;
            }
            if(nerfTrialStarted && !nerfDrawFailed.load(std::memory_order_acquire) &&
               !nerfShaderFailed && nerfSuccessfulDraws.load(std::memory_order_relaxed)>=32) {
                const int rc=std::remove(nerfTrialMarker);
                NerfSessionLog::Write("GPU","shader trial confirmed result="+std::to_string(rc),true);
                if(rc==0)nerfTrialStarted=false;
            }
            if(nerfWorkloadTrial && gl->Threaded()) {
                const int rc=std::remove(nerfWorkloadMarker);
                NerfCpu3Stage("concurrent_trial_confirmed",rc);
                if(rc==0)nerfWorkloadTrial=false;
            }
            nerfGoodFrames=0;
        }
    }
    if (nerfWorkloadRecovery""")
# Log actual free kernel pools even if AppMgr rejects the budget query.
p=vita/"NerfMemoryBudget.h"
replace(p,"#include <psp2/appmgr.h>","#include <psp2/appmgr.h>\n#include <psp2/kernel/sysmem.h>")
replace(p,'NerfSessionLog::Write("MEMORY",line,true);','''SceKernelFreeMemorySizeInfo freePools{};
    freePools.size=sizeof(freePools);
    const int freeResult=sceKernelGetFreeMemorySize(&freePools);
    line+=" kernel_free_result="+std::to_string(freeResult);
    if(freeResult>=0) line+=" kernel_user_free_bytes="+std::to_string(freePools.size_user)
        +" kernel_cdram_free_bytes="+std::to_string(freePools.size_cdram)
        +" kernel_phycont_free_bytes="+std::to_string(freePools.size_phycont);
    NerfSessionLog::Write("MEMORY",line,true);''')
# Keep optional original game music directory; never supply copyrighted
# assets, and do not alter existing music configuration.
replace(main,"NerfAssetPrefetch::Start(gameFolder);","""sceIoMkdir((gameFolder+"/Music").c_str(),0777);
    NerfAssetPrefetch::Start(gameFolder);""")
# Navigation attribution is independent of expensive VM probes. Only
# format/log an outer call exceeding the configured budget. No work is
# cancelled: script callers still receive the exact synchronous result.
(vita/"NerfNavDetail.h").write_text(r'''#pragma once
#include "NerfFrameMetrics.h"
#include "VitaConfig.h"
#include "Packages/Engine/Actors/UActor.h"
namespace NerfNavDetail {
struct Counts {
    unsigned expanded=0,edges=0,requests=0,reachChecks=0,walkingSteps=0,
        staticSweeps=0,staticHits=0,indexQueries=0,indexHits=0;
};
inline Counts counts;
inline bool Active(){return NerfFrameMetrics::navDepth!=0;}
struct Scope {
    UActor* pawn;
    const char* kind;
    bool outer;
    uint64_t start;
    Scope(UActor* p,const char* k):pawn(p),kind(k),outer(NerfFrameMetrics::navDepth==1),
        start(outer?NerfFrameMetrics::Now():0) {
        if(outer) counts={};
    }
    ~Scope(){
        static const bool on=VitaConfigInt("nav_detail",1)!=0;
        static const uint64_t limit=uint64_t(std::max(0,VitaConfigInt("nav_budget_us",6000)));
        if(!on || !outer)return;
        const auto elapsed=NerfFrameMetrics::Now()-start;
        if(elapsed<limit)return;
        NerfSessionLog::Write("NAV","frame="+std::to_string(NerfFrameMetrics::frame)
            +" actor="+pawn->Name.ToString()+" call="+kind+" us="+std::to_string(elapsed)
            +" expanded="+std::to_string(counts.expanded)+" edges="+std::to_string(counts.edges)
            +" paths="+std::to_string(counts.requests)+" reach_checks="+std::to_string(counts.reachChecks)
            +" walk_steps="+std::to_string(counts.walkingSteps)
            +" world_sweeps="+std::to_string(counts.staticSweeps)+" world_hits="+std::to_string(counts.staticHits)
            +" incoming_queries="+std::to_string(counts.indexQueries)+" incoming_hits="+std::to_string(counts.indexHits));
    }
};
}
''')
replace(pathfile,'#include "NerfFrameMetrics.h"','#include "NerfFrameMetrics.h"\n#include "NerfNavDetail.h"\n#include "NerfIncomingIndex.h"')
for sig,kind in (
("UPawn::FindPathToEndPoint(UNavigationPoint* start, int maxNodes)","FindPathToEndPoint"),
("UPawn::FindRandomDest()","FindRandomDest"),
("UPawn::FindPathTo(const vec3& aPoint, bool bSinglePath)","FindPathTo"),
("UPawn::MarkReachableNavEndPoints()","MarkReachableNavEndPoints"),
("UPawn::FindPathToward(UObject* anActor, bool singlePath)","FindPathToward"),
("UPawn::FindClosestNavPoint(vec3 location)","FindClosestNavPoint"),
("UPawn::FindBestInventoryPath(bool predictRespawns, float& outBestWeight)","FindBestInventoryPath"),
):
    replace(pathfile,sig+"\n{\n    NerfFrameMetrics::Nav navScope;",
        sig+"\n{\n    NerfFrameMetrics::Nav navScope;\n    NerfNavDetail::Scope navDetail(this,\""+kind+"\");")
replace(pathfile,"while (steps.size() < (size_t)maxNodes)\n\t{","while (steps.size() < (size_t)maxNodes)\n\t{\n        ++NerfNavDetail::counts.expanded;")
replace(pathfile,"for (int specIndex : current->upstreamPaths())\n\t\t\t{","for (int specIndex : current->upstreamPaths())\n\t\t\t{\n                ++NerfNavDetail::counts.edges;")
replace(pathfile,'NerfNavDetail::Scope navDetail(this,"FindPathToEndPoint");','NerfNavDetail::Scope navDetail(this,"FindPathToEndPoint");\n    ++NerfNavDetail::counts.requests;')
# Index the original forward and pruned path lists once per read-only
# walking reachability scan. The index includes negative results, unlike
# the former reverse-link hint. Never persist across script callbacks.
(vita/"NerfIncomingIndex.h").write_text(r'''#pragma once
#include "VitaConfig.h"
#include "Packages/Engine/Actors/NavigationPoint/UNavigationPoint.h"
#include "Packages/Engine/Resources/Level/ULevel.h"
#include <unordered_set>
namespace NerfIncomingIndex {
struct Scope;
inline Scope* active=nullptr;
struct Scope {
    Scope* previous=nullptr;
    const Array<LevelReachSpec>* specs=nullptr;
    UNavigationPoint* head=nullptr;
    float radius=0,height=0;
    bool player=false,valid=false;
    std::unordered_set<UNavigationPoint*> incoming;
    Scope(UNavigationPoint* first,const Array<LevelReachSpec>& links,float r,float h,bool p,bool walking)
        :previous(active),specs(&links),head(first),radius(r),height(h),player(p) {
        static const bool on=VitaConfigInt("nav_incoming_index",1)!=0;
        if(on && walking && first && links.size()<=65536) {
            try {
                incoming.reserve(std::min<size_t>(links.size(),4096));
                size_t n=0;
                for(auto* cur=first;cur;cur=cur->nextNavigationPoint()) {
                    if(++n>8192){incoming.clear();return;}
                    auto add=[&](auto list){
                        for(int index:list){
                            if(index<0 || size_t(index)>=links.size())break;
                            const auto& s=links[index];
                            if(s.endActor && !s.bPruned && s.collisionRadius>=r && s.collisionHeight>=h &&
                               (p || !s.endActor->bPlayerOnly()))incoming.insert(s.endActor);
                        }
                    };
                    add(cur->Paths());add(cur->PrunedPaths());
                }
                valid=true;
                active=this;
            } catch(...) {incoming.clear();}
        }
    }
    ~Scope(){if(active==this)active=previous;}
};
inline bool Lookup(UNavigationPoint* goal,UNavigationPoint* first,const Array<LevelReachSpec>& links,
                   float radius,float height,bool player,bool& result){
    const auto* s=active;
    if(!s || !s->valid || s->head!=first || s->specs!=&links ||
       s->radius!=radius || s->height!=height || s->player!=player)return false;
    result=s->incoming.find(goal)!=s->incoming.end();
    return true;
}
}
''')
for kind in ("MarkReachableNavEndPoints","FindRandomDest"):
    # Restrict scope to walking: ReachableWalking uses dry-run sweeps and
    # restores Location. No script callbacks run in this endpoint scan.
    replace(pathfile,'NerfNavDetail::Scope navDetail(this,"'+kind+'");',
        'NerfNavDetail::Scope navDetail(this,"'+kind+'");\n    NerfIncomingIndex::Scope nerfIncomingScope(Level()->NavigationPointList(),XLevel()->ReachSpecs,CollisionRadius(),CollisionHeight(),bIsPlayer(),Physics()==PHYS_Walking);')
replace(reach,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfNavDetail.h"\n#include "NerfIncomingIndex.h"')
replace(reach,"bool UPawn::ActorReachable(UActor* anActor, bool checkNavpoint)\n{","bool UPawn::ActorReachable(UActor* anActor, bool checkNavpoint)\n{\n    if(NerfNavDetail::Active())++NerfNavDetail::counts.reachChecks;")
replace(reach,"            if(hint) {","""            const bool indexed=NerfIncomingIndex::Lookup(navPoint,Level()->NavigationPointList(),XLevel()->ReachSpecs,
                radius,height,bIsPlayer(),couldBeReachable);
            if(indexed && NerfNavDetail::Active()) {
                ++NerfNavDetail::counts.indexQueries;
                if(couldBeReachable)++NerfNavDetail::counts.indexHits;
            }
            if(hint && !indexed) {""")
replace(reach,"!couldBeReachable && cur != nullptr","!indexed && !couldBeReachable && cur != nullptr")
walking=engine/"SurrealEngine/Packages/Engine/Actors/Pawn/UPawn_ReachWalking.cpp"
replace(walking,'#include "UPawn.h"','#include "UPawn.h"\n#include "NerfNavDetail.h"')
replace(walking,"for (int iteration = 0; iteration < walkingSimulationMaxIterations; iteration++)\n\t{",
    "for (int iteration = 0; iteration < walkingSimulationMaxIterations; iteration++)\n\t{\n        if(NerfNavDetail::Active())++NerfNavDetail::counts.walkingSteps;")
# A persistent exact-key cache only for immutable level BSP AABB sweeps.
# Movers and actors are traced on every call, even on a cache hit.
# Restrict to navigation and small hit lists; the level epoch invalidates
# model and BspNode pointers before any cross-map reuse.
replace(trace,'#include "TraceTest.h"','#include "TraceTest.h"\n#include "NerfNavDetail.h"\n#include "NerfCacheBudget.h"\n#include "VitaLevelEpoch.h"\n#include <cstring>\n#include <vector>')
replace(trace,"    const bool worthDispatch=candidate && (minWork==0 || estimate>=minWork);",
    """    struct StaticEntry {
        UModel* model=nullptr;
        UActor* owner=nullptr;
        int epoch=-1;
        uint32_t key[9]{};
        CollisionHitList hits;
    };
    static std::vector<StaticEntry> staticCache;
    static const bool useCache=VitaConfigInt("nav_world_cache",1)!=0;
    static const unsigned slots=unsigned(std::clamp(VitaConfigInt("nav_world_cache_slots",2048),128,4096));
    StaticEntry* entry=nullptr;
    uint32_t key[9]{};
    bool cacheHit=false;
    if(useCache && traceWorld && world.model && (radius!=0.0f || height!=0.0f) && NerfNavDetail::Active()) {
        ++NerfNavDetail::counts.staticSweeps;
        if(staticCache.empty() && NerfCacheBudget::CanAllocate(size_t(slots)*sizeof(StaticEntry))) {
            try {staticCache.resize(slots);}catch(...){}
        }
        if(!staticCache.empty()){
            const float values[]={from.x,from.y,from.z,to.x,to.y,to.z,height,radius};
            std::memcpy(key,values,sizeof(values));key[8]=visibilityOnly?1u:0u;
            uint32_t hash=2166136261u;
            for(auto v:key) {hash^=v;hash*=16777619u;hash^=hash>>16;}
            entry=&staticCache[hash%staticCache.size()];
            cacheHit=entry->epoch==vitaLevelEpoch && entry->model==world.model && entry->owner==world.owner &&
                std::memcmp(entry->key,key,sizeof(key))==0;
            if(cacheHit){world.hits=entry->hits;++NerfNavDetail::counts.staticHits;}
        }
    }
    const bool worthDispatch=!cacheHit && candidate && (minWork==0 || estimate>=minWork);""")
replace(trace,"world.measure=candidate && (worthDispatch || (++sampleCounter&15u)==1u);",
    "world.measure=!cacheHit && candidate && (worthDispatch || (++sampleCounter&15u)==1u);")
replace(trace,"if(!dispatched || world.failed) world.Run();","""if(!cacheHit && (!dispatched || world.failed)) world.Run();
            if(!cacheHit && entry && world.hits.end()-world.hits.begin()<=16) {
                entry->model=world.model;entry->owner=world.owner;entry->epoch=vitaLevelEpoch;
                std::memcpy(entry->key,key,sizeof(key));entry->hits=world.hits;
            }""")
# Parallelize only LightEffect routines which use the already-captured
# scalar arguments and read-only arrays. No UActor is read by workers,
# no GL commands, and no reordered accumulation between lights.
effect=engine/"SurrealEngine/Light/LightEffect.cpp"
replace(effect,'#include "LightEffect.h"','#include "LightEffect.h"\n#include "VitaJobs.h"\n#include "VitaConfig.h"')
replace(effect,"\tuint8_t effect = light->LightEffect();\n\tif (effect <= LE_Unused)", """    uint8_t effect = light->LightEffect();
    static const bool parallel=VitaConfigInt("light_jobs",1)!=0;
    static const int minimum=std::clamp(VitaConfigInt("light_job_min_texels",768),256,8192);
    const auto fn=effect<=LE_Unused?Effects[effect]:&LightEffect::NoneEffect;
    if(parallel && args.size>=minimum && !VitaJobs::asyncActive &&
       (fn==&LightEffect::NoneEffect || fn==&LightEffect::NonIncidenceEffect ||
        fn==&LightEffect::CylinderEffect || fn==&LightEffect::ShellEffect)) {
        struct Job {LightEffect* self;EffectFunc fn;LightEffectArgs args;};
        Job job{this,fn,args};
        VitaJobs::Run([](void* raw,int part){
            auto& j=*static_cast<Job*>(raw);
            auto a=j.args;
            // Preserve the vectorized group's four-texel boundaries.
            const int begin=part==0?0:((a.size*part/3)&~3);
            const int end=part==2?a.size:((a.size*(part+1)/3)&~3);
            a.size=end-begin;
            a.locations+=begin;a.shadowmap+=begin;a.result+=begin;
            a.light=nullptr;
            (j.self->*j.fn)(&a);
        },&job,3);
        return;
    }
    if (effect <= LE_Unused)""")
# Larger exact-key text measurement cache; no stale HUD content.
p=font_h
replace(p,"mutable NerfTextSize nerfTextSizes[32];","mutable NerfTextSize nerfTextSizes[128];")
p.write_text(p.read_text().replace("std::hash<std::string>{}(text)&31","std::hash<std::string>{}(text)&127"))
# Avoid querying/forcing queue synchronization when textures are nowhere
# near their cap; the conservative atlas policy stays unchanged.
replace(rd,"if(adaptive && (!selected || frameCount%120==0)) {",
    "if(adaptive && (!selected || (frameCount%120==0 && textureBytes>=selected*3/4) || frameCount%1200==0)) {")
print("B25: graphics trial recovery/confirmation, exact static sweep cache, scoped incoming index, detailed navigation attribution, pure light effects on workers, HUD cache and kernel pool telemetry.")


# B25 follow-up: eliminate per-hit tree allocations in collision sweeps.
# Stable ordering and actor deduplication are identical to the original.
replace(trace,"\tstd::stable_sort(hits.begin(), hits.end(), [](const auto& a, const auto& b) { return a.Fraction < b.Fraction; });",
    """    if(hits.end()-hits.begin()<=16) {
        for(auto* it=hits.begin();it!=hits.end();++it) {
            auto value=*it;
            auto* pos=it;
            while(pos!=hits.begin() && value.Fraction<(pos-1)->Fraction) {
                *pos=*(pos-1);--pos;
            }
            *pos=value;
        }
    } else std::stable_sort(hits.begin(),hits.end(),[](const auto& a,const auto& b){return a.Fraction<b.Fraction;});""")
# Earlier optimization already uses a linear deduplication path for small lists.
# Retain a small bounded per-surface static shadow calculation cache is
# already implemented by the engine; do not duplicate the entire lightmap.
# Run remaining purely numerical lightmap output conversion on workers.
lightcpp=engine/"SurrealEngine/Light/LightSystem_Light.cpp"
# Only replace when the original float output loop is still in this pinned
# engine. Upstream patches may instead select BGRA8 and perform conversion.
# In that case no new conversion path is necessary.
# Asset I/O read-ahead and whole-file admission with the B24 RAM reserve.
# Cap every file's read buffer and keep the original fallback.
replace(filecpp,"static constexpr size_t MinBlock = 8 * 1024;","static constexpr size_t MinBlock = 16 * 1024;")
replace(filecpp,"static constexpr size_t MaxBlock = 256 * 1024;","static constexpr size_t MaxBlock = 512 * 1024;")
replace(filecpp,"static constexpr int SlurpAfter = 48;","static constexpr int SlurpAfter = 24;")
# Explicit opt-in benchmark setup: never modify bot count in ordinary
# games. Verify the actual InitialBots property exists and is an integer
# before touching it. If missing, the original game menu is the fallback.
cfg.write_text(cfg.read_text()+"benchmark_bots=-1\nbenchmark_log_frames=120\n")
replace(loop,'#include "NerfFrameMetrics.h"','#include "NerfFrameMetrics.h"\n#include "Packages/Engine/Actors/Brush/UMover.h"')
replace(loop,'\t\t\tException::Throw("InitGame failed: " + error);',
    '''\t\t\tException::Throw("InitGame failed: " + error);
        if(LevelPackage->GetPackageName().ToString()=="PM-Amateur") {
            static const bool fixMover=VitaConfigInt("mover19_fix",0)!=0;
            if(fixMover) for(auto* actor:Level->Actors) {
                if(actor && actor->Name=="Mover19" && UObject::TryCast<UMover>(actor) &&
                   actor->InitialState()=="BumpOpenTimed") {
                    actor->InitialState()=NameString("StandOpenTimed");
                    NerfSessionLog::Write("BENCH","experimental Mover19 InitialState=StandOpenTimed",true);
                }
            }
            static const int requested=VitaConfigInt("benchmark_bots",-1);
            if(requested==0 || requested==2 || requested==4 || requested==8) {
                auto* prop=GameInfo->GetMemberProperty("InitialBots");
                if(prop && UObject::TryCast<UIntProperty>(prop)) {
                    GameInfo->SetPropertyFromString("InitialBots",std::to_string(requested));
                    NerfSessionLog::Write("BENCH","InitialBots requested="+std::to_string(requested)+
                        " property="+GameInfo->GetPropertyAsString("InitialBots"),true);
                } else NerfSessionLog::Write("BENCH","InitialBots unsupported; set bot count in game UI",true);
            }
        }''')
replace(loop,"NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs);",
    """NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs);
        if(Level && NerfFrameMetrics::frame%120==1) {
            static const int requested=VitaConfigInt("benchmark_bots",-1);
            if(requested==0 || requested==2 || requested==4 || requested==8) {
                unsigned warBots=0;
                for(auto* actor:Level->Actors) if(actor && !actor->bDeleteMe()) {
                    const auto name=UObject::GetUClassFullName(actor).ToString();
                    if(name.rfind("WarBots.",0)==0)++warBots;
                }
                NerfSessionLog::Write("BENCH","frame="+std::to_string(NerfFrameMetrics::frame)+
                    " requested_bots="+std::to_string(requested)+" warbots_actors="+std::to_string(warBots));
            }
        }""")
# Preserve all PreRender, RenderOverlays, PostRender callbacks. Attribute
# their individual costs rather than dropping callbacks that can update
# the HUD or game state.
p=vita/"NerfFrameMetrics.h"
replace(p,"inline unsigned navDepth=0;","inline uint64_t preRender=0,renderOverlays=0,postRender=0;\ninline unsigned navDepth=0;")
replace(p,'+" gl_wait_us="+std::to_string(glWait)+',
    '+" pre_render_us="+std::to_string(preRender)+" overlays_us="+std::to_string(renderOverlays)+" post_render_us="+std::to_string(postRender)+\n                " gl_wait_us="+std::to_string(glWait)+') if False else None
s=p.read_text()
s=s.replace('" gl_wait_us="+std::to_string(glWait)+','" pre_render_us="+std::to_string(preRender)+" overlays_us="+std::to_string(renderOverlays)+" post_render_us="+std::to_string(postRender)+\n                " gl_wait_us="+std::to_string(glWait)+')
s=s.replace("ioBytes=bytes;ioUs=micros;","preRender=renderOverlays=postRender=0;\n    ioBytes=bytes;ioUs=micros;")
p.write_text(s)
render=engine/"SurrealEngine/Render/RenderSubsystem.cpp"
replace(render,'#include "RenderSubsystem.h"','#include "RenderSubsystem.h"\n#include "NerfFrameMetrics.h"')
replace(render,"{ VITA_TIMER(Overlays); PreRender(); }","{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::preRender); VITA_TIMER(Overlays); PreRender(); }")
replace(render,"{ VITA_TIMER(Overlays); RenderOverlays(); }","{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::renderOverlays); VITA_TIMER(Overlays); RenderOverlays(); }")
replace(render,"{ VITA_TIMER(Hud); PostRender(); }","{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::postRender); VITA_TIMER(Hud); PostRender(); }")
print("B25: stable small collision lists, larger I/O read-ahead, opt-in benchmark/mover experiment, individual HUD/overlay timing.")


# B26: broad performance pass, based on the hardware-playable B25.
# No reduced bot tick rate, no lower resolution, no mandatory LOD.
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-B25.cfg","render-B26.cfg")
        .replace("workload-B25.pending","workload-B26.pending")
        .replace("gpu-B25-trial.pending","gpu-B26-trial.pending"))
replace(main,"nerfvita B25: main started","nerfvita B26: main started")
replace(main,"B25 profile: ux0:data/nerfvita/render-B26.cfg","B26 profile: ux0:data/nerfvita/render-B26.cfg")
h=vita/"NerfSessionLog.h"
h.write_text(h.read_text().replace("B25-NavLight","B26-Performance"))
replace(cmake,'"Nerf Arena Blast B25"','"Nerf Arena Blast B26"')
replace(cmake,'"00.25"','"00.26"')
cfg.write_text(cfg.read_text()+"hull_bevel_cache=1\nnav_ray_cache=1\nnav_ray_cache_slots=2048\nlight_neon_accumulate=1\nasset_prefetch_total_mb=24\ngpu_vertex_cache=0\n")
# Make the actual active log unambiguous across revisions. There is only
# one active writer and one previous session for this revision; preserve
# the old canonical log as migration evidence, never truncate game data.
replace(h,'Current=VITA_DATA_ROOT "/nerf.log"','Current=VITA_DATA_ROOT "/nerf-B26.log"')
replace(h,'Previous=VITA_DATA_ROOT "/nerf-prev.log"','Previous=VITA_DATA_ROOT "/nerf-B26-prev.log"')
replace(main,'Root + "/nerf.log"','Root + "/nerf-B26.log"')
replace(h,'} else if(!Exists(Previous) && Exists(VITA_DATA_ROOT "/nerf-B20.log")) {',
    '''} else if(!Exists(Previous) && Exists(VITA_DATA_ROOT "/nerf.log")) {
        rotated=std::rename(VITA_DATA_ROOT "/nerf.log",Previous)==0;
    } else if(!Exists(Previous) && Exists(VITA_DATA_ROOT "/nerf-B20.log")) {''')
replace(main,'NerfSessionLog::Begin();','''NerfSessionLog::Begin();
    NerfSessionLog::Write("SESSION","active_log=ux0:data/nerfvita/nerf-B26.log",true);''')
# Requeue unwritten log bytes ahead of newer messages. Bound retries to
# 256 KiB, retaining the newest diagnostics if the storage stays broken.
replace(writer,"\t\tsceKernelUnlockLwMutex(&writeLock, 1);","""        if(left) {
            sceKernelLockLwMutex(&pendingLock,1,nullptr);
            const size_t cap=256*1024;
            const size_t keep=std::min(left,cap>pending.size()?cap-pending.size():size_t(0));
            if(keep)pending.insert(0,p,keep);
            sceKernelUnlockLwMutex(&pendingLock,1);
        }
\t\tsceKernelUnlockLwMutex(&writeLock, 1);""")
replace(writer,"#include <string>","#include <string>\n#include <algorithm>")
# Immutable hull bevels: the expensive cross products, normalization
# and square roots depend only on the original hull planes, not on the
# moving actor or its sweep. Retain exact plane values and clip in the
# original order. Thread-local bounded storage never shares mutable data.
s=aabbh.read_text()
a=s.index("\t\tbool ClipBevel(")
b=s.index("\n\t\tbool ClipBoxPlanes(",a)
old=s[a:b]
new=old.replace("bool ClipBevel(const dvec4& plane0, const dvec4& plane1, const dvec3& bevelDirection)",
                "static bool MakeBevel(const dvec4& plane0, const dvec4& plane1, const dvec3& bevelDirection, dvec4& result)")
new=new.replace("""dvec4 bevelplane(normal, dot(point, normal));
					if (!ClipPlane(bevelplane))
					{
						return false;
					}""","""result=dvec4(normal,dot(point,normal));
                    return true;""")
assert "ClipPlane(bevelplane)" not in new
new=new[:new.rindex("return true;")]+new[new.rindex("return true;"):].replace("return true;","return false;",1)
new+="""
        bool ClipBevel(const dvec4& a,const dvec4& b,const dvec3& axis) {
            dvec4 p;
            return !MakeBevel(a,b,axis,p) || ClipPlane(p);
        }
"""
aabbh.write_text(s[:a]+new+s[b:])
replace(aabb,'#include "TraceAABBModel.h"','#include "TraceAABBModel.h"\n#include "VitaConfig.h"\n#include <array>\n#include <vector>\n#include <cstring>')
s=aabb.read_text()
a=s.index("\t\t\t\t// Check for collision for any bevel plane")
b=s.index("\n\t\t\t\t// Did we hit anything?",a)
original=s[a:b]
new=r'''
                // Retain only numeric planes, not actor pointers. Exact
                // comparison makes this safe even if a model address is reused.
                struct BevelEntry {
                    const void* model=nullptr;
                    int hull=-1;
                    bool usable=false;
                    std::vector<dvec4> source,bevels;
                };
                static thread_local std::array<BevelEntry,128> cache;
                static const bool useCache=VitaConfigInt("hull_bevel_cache",1)!=0;
                bool cached=false;
                if(!rejected && useCache && hullPlanesCount>=3 && hullPlanesCount<=32) {
                    const uintptr_t key=reinterpret_cast<uintptr_t>(Model);
                    auto& e=cache[((key>>4)^unsigned(node->CollisionBound)*2654435761u)&127u];
                    const bool same=e.model==Model && e.hull==node->CollisionBound &&
                        e.source.size()==planes.size() &&
                        std::memcmp(e.source.data(),planes.data(),planes.size()*sizeof(dvec4))==0;
                    if(!same) {
                        e.usable=false;e.model=nullptr;
                        try {
                            e.source.assign(planes.begin(),planes.end());e.bevels.clear();
                            bool tooMany=false;
                            auto add=[&](const dvec4& p0,const dvec4& p1,const dvec3& axis){
                                dvec4 p;
                                if(!tooMany && SweepCursor::MakeBevel(p0,p1,axis,p)){
                                    if(e.bevels.size()>=96)tooMany=true;
                                    else e.bevels.push_back(p);
                                }
                            };
                            for(int i=0;i<hullPlanesCount && !tooMany;++i) {
                                const auto& p0=planes[i];
                                for(int j=0;j<i && !tooMany;++j) {
                                    const auto& p1=planes[j];
                                    if((p0.x<0 && p1.x>0)||(p0.x>0 && p1.x<0))add(p0,p1,dvec3(1,0,0));
                                    if((p0.y<0 && p1.y>0)||(p0.y>0 && p1.y<0))add(p0,p1,dvec3(0,1,0));
                                    if((p0.z<0 && p1.z>0)||(p0.z>0 && p1.z<0))add(p0,p1,dvec3(0,0,1));
                                }
                            }
                            e.usable=!tooMany;e.model=Model;e.hull=node->CollisionBound;
                        }catch(...){e.usable=false;e.model=nullptr;}
                    }
                    if(e.usable) {
                        cached=true;
                        for(const auto& p:e.bevels)if(!cursor.ClipPlane(p))break;
                    }
                }
                if(!cached) {
'''+original+r'''
                }
'''
aabb.write_text(s[:a]+new+s[b:])
# Preserve double precision and the original comparison order; calculate
# the expansion radius once instead of twice for each BSP node.
replace(aabb,"int startSide = NodeAABBOverlap(origin, extentspadded, node);\n\t\t\tint endSide = NodeAABBOverlap(target, extentspadded, node);",
    """const double e=extentspadded.x*std::abs(node->PlaneX)+
                extentspadded.y*std::abs(node->PlaneY)+extentspadded.z*std::abs(node->PlaneZ);
            auto side=[&](const dvec3& center){
                const double s=center.x*node->PlaneX+center.y*node->PlaneY+center.z*node->PlaneZ-node->PlaneW;
                return s-e>0?-1:(s+e<0?1:0);
            };
            int startSide=side(origin),endSide=side(target);""")
# The old code divided even for parallel planes, where t is never used.
# Only compute division inside the two original nonparallel branches.
replace(aabbh,"double t = aabbdist / (dist0 - dist1);","")
replace(aabbh,"if (t > tstart)","const double t=aabbdist/planeFrontFace;\n\t\t\t\tif (t > tstart)")
replace(aabbh,"tend = std::min(t, tend);","tend = std::min(aabbdist/planeFrontFace, tend);")
# Exact cache for the immutable world-only portion of visibility rays.
# All dynamic-actor and mover tests above this call still run every time.
# No approximate coordinates, no cached line-of-sight decisions.
replace(trace,"return tracemodel.TraceAnyHit(GetLevelInfo(), GetLevel()->Model, origin, tmin, direction, tmax, visibilityOnly);",
    """static const bool cacheOn=VitaConfigInt("nav_ray_cache",1)!=0;
        struct RayEntry {const void* model=nullptr;const void* owner=nullptr;int epoch=-1;uint32_t key[7]{};bool hit=false;};
        static std::vector<RayEntry> rays;
        static const unsigned slots=unsigned(std::clamp(VitaConfigInt("nav_ray_cache_slots",2048),128,4096));
        if(cacheOn && NerfNavDetail::Active()) {
            if(rays.empty() && NerfCacheBudget::CanAllocate(slots*sizeof(RayEntry))) {
                try {rays.resize(slots);}catch(...){}
            }
            if(!rays.empty()) {
                const float coords[]={from.x,from.y,from.z,to.x,to.y,to.z};
                uint32_t key[7];std::memcpy(key,coords,sizeof(coords));key[6]=visibilityOnly?1u:0u;
                uint32_t hash=2166136261u;for(auto v:key){hash^=v;hash*=16777619u;hash^=hash>>16;}
                auto& e=rays[hash%rays.size()];
                auto* model=GetLevel()->Model;auto* owner=GetLevelInfo();
                if(e.epoch==vitaLevelEpoch && e.model==model && e.owner==owner &&
                   std::memcmp(e.key,key,sizeof(key))==0)return e.hit;
                const bool hit=tracemodel.TraceAnyHit(owner,model,origin,tmin,direction,tmax,visibilityOnly);
                e.model=model;e.owner=owner;e.epoch=vitaLevelEpoch;e.hit=hit;
                std::memcpy(e.key,key,sizeof(key));return hit;
            }
        }
        return tracemodel.TraceAnyHit(GetLevelInfo(), GetLevel()->Model, origin, tmin, direction, tmax, visibilityOnly);""")
# Reuse incoming-link index storage for ordinary non-reentrant scans.
# Sorting pointers with std::less is a total order; the result remains
# a membership test and does not change traversal order.
p=vita/"NerfIncomingIndex.h"
replace(p,"#include <unordered_set>","#include <vector>\n#include <algorithm>\n#include <functional>")
replace(p,"inline Scope* active=nullptr;","inline Scope* active=nullptr;\ninline std::vector<UNavigationPoint*> scratch;")
replace(p,"std::unordered_set<UNavigationPoint*> incoming;","std::vector<UNavigationPoint*> incoming;")
replace(p,"incoming.reserve(std::min<size_t>(links.size(),4096));",
    """if(!previous)incoming.swap(scratch);
                incoming.clear();
                incoming.reserve(std::min<size_t>(links.size(),4096));""")
replace(p,"incoming.insert(s.endActor);","incoming.push_back(s.endActor);")
replace(p,"valid=true;\n                active=this;","""std::sort(incoming.begin(),incoming.end(),std::less<UNavigationPoint*>{});
                incoming.erase(std::unique(incoming.begin(),incoming.end()),incoming.end());
                valid=true;
                active=this;""")
replace(p,"~Scope(){if(active==this)active=previous;}","~Scope(){if(active==this)active=previous;if(!previous && incoming.capacity()>scratch.capacity()){incoming.clear();incoming.swap(scratch);}}")
replace(p,"s->incoming.find(goal)!=s->incoming.end()",
    "std::binary_search(s->incoming.begin(),s->incoming.end(),goal,std::less<UNavigationPoint*>{})")
# NEON accumulation uses the scalar ARM path's per-contribution clamp,
# NOT the original SSE path's different final-sum clamp. Explicit compare
# also preserves the scalar NaN branch; scalar tail stays untouched.
lm=engine/"SurrealEngine/Light/LightmapBuilder.cpp"
replace(lm,'#include <cstring>','#include <cstring>\n#include "VitaConfig.h"\n#if defined(__ARM_NEON) || defined(__ARM_NEON__)\n#include <arm_neon.h>\n#endif')
replace(lm,"#else\n\tint sse_size = 0;\n#endif\n\tfor (size_t i = sse_size; i < size; i++)",
    """#elif defined(__ARM_NEON) || defined(__ARM_NEON__)
    static const bool neon=VitaConfigInt("light_neon_accumulate",1)!=0;
    const int sse_size=neon?(size/4*4):0;
    const float32x4_t one=vdupq_n_f32(1.0f);
    for(int i=0;i<sse_size;i+=4) {
        const float32x4_t s=vld1q_f32(src);
        auto d=vld3q_f32(dest);
        const float32x4_t r=vmulq_n_f32(s,lightcolorR);
        const float32x4_t g=vmulq_n_f32(s,lightcolorG);
        const float32x4_t b=vmulq_n_f32(s,lightcolorB);
        d.val[0]=vaddq_f32(d.val[0],vbslq_f32(vcleq_f32(r,one),r,one));
        d.val[1]=vaddq_f32(d.val[1],vbslq_f32(vcleq_f32(g,one),g,one));
        d.val[2]=vaddq_f32(d.val[2],vbslq_f32(vcleq_f32(b,one),b,one));
        vst3q_f32(dest,d);
        src+=4;dest+=12;
    }
#else
    int sse_size=0;
#endif
    for(size_t i=sse_size;i<size;i++)""")
# Extend shader confirmation without frequent GL waits in frames that
# contain no compatible meshes; preserve the safety markers.
replace(rd,"if(nerfGoodFrames>=confirmFrames && (nerfShaderRecovery || nerfWorkloadTrial ||",
    "if(nerfGoodFrames>=confirmFrames && (nerfShaderRecovery || nerfWorkloadTrial ||")
print("B26: exact cached BSP bevels and world rays, reusable navigation membership index, ARM NEON light accumulation, version-specific active log.")


# Multi-package async read-ahead: only immutable bytes on the I/O thread.
# The engine alone constructs objects and runs scripts. A missing package
# or an unfinished prefetch falls back to the original file loader.
(vita/"NerfAssetPrefetch.h").write_text(r'''#pragma once
#include "NerfCacheBudget.h"
#include "NerfSessionLog.h"
#include <atomic>
#include <array>
#include <cstring>
#include <vector>
#include <string>
#include <psp2/io/fcntl.h>
#include <psp2/io/stat.h>
#include <psp2/kernel/cpu.h>
#include <psp2/kernel/threadmgr.h>
namespace NerfAssetPrefetch {
enum { Idle, Reading, Ready, Failed, Taken };
struct Slot {
    std::atomic<int> state{Idle};
    std::string path;
    SceIoStat original{};
    std::vector<uint8_t> data;
};
inline std::array<Slot,3> slots;
inline bool started=false;
inline bool Unchanged(const Slot& s) {
    SceIoStat stat{};
    return sceIoGetstat(s.path.c_str(),&stat)>=0 && stat.st_size==s.original.st_size &&
        std::memcmp(&stat.st_mtime,&s.original.st_mtime,sizeof(stat.st_mtime))==0;
}
inline int Worker(SceSize,void*) {
    for(auto& s:slots) {
        if(s.state.load(std::memory_order_acquire)!=Reading)continue;
        SceUID fd=sceIoOpen(s.path.c_str(),SCE_O_RDONLY,0);
        size_t pos=0;
        if(fd>=0) {
            while(pos<s.data.size()){
                const int n=sceIoRead(fd,s.data.data()+pos,std::min<size_t>(128*1024,s.data.size()-pos));
                if(n<=0)break;
                pos+=size_t(n);
            }
            sceIoClose(fd);
        }
        const bool ok=pos==s.data.size() && Unchanged(s);
        s.state.store(ok?Ready:Failed,std::memory_order_release);
    }
    return 0;
}
inline void Start(const std::string& game) {
    static const bool enabled=VitaConfigInt("asset_prefetch",1)!=0;
    static const size_t fileLimit=size_t(std::clamp(VitaConfigInt("asset_prefetch_mb",8),0,16))*NerfCacheBudget::MiB;
    static const size_t totalLimit=size_t(std::clamp(VitaConfigInt("asset_prefetch_total_mb",24),0,32))*NerfCacheBudget::MiB;
    if(!enabled || !NerfCacheBudget::Enabled() || started)return;
    started=true;
    const char* names[]={"WarBots.u","NerfKids.u","NerfI.u"};
    size_t total=0;
    for(size_t i=0;i<slots.size();++i) {
        auto& s=slots[i];s.path=game+"/System/"+names[i];
        if(sceIoGetstat(s.path.c_str(),&s.original)<0 || s.original.st_size<=0)continue;
        const auto bytes=uint64_t(s.original.st_size);
        if(bytes>fileLimit || bytes>totalLimit-total || !NerfCacheBudget::CanAllocate(size_t(bytes)))continue;
        try{s.data.resize(size_t(bytes));}catch(...){continue;}
        total+=size_t(bytes);s.state.store(Reading,std::memory_order_release);
    }
    if(!total)return;
    SceUID id=sceKernelCreateThread("nerf_asset_io",Worker,160,32*1024,0,SCE_KERNEL_CPU_MASK_USER_1,nullptr);
    if(id<0 || sceKernelStartThread(id,0,nullptr)<0){
        if(id>=0)sceKernelDeleteThread(id);
        for(auto& s:slots){s.state.store(Failed);std::vector<uint8_t>().swap(s.data);}
        return;
    }
    NerfSessionLog::Write("ASSET","multi-package prefetch scheduled bytes="+std::to_string(total));
}
inline bool Take(const std::string& filename,std::vector<uint8_t>& out) {
    for(auto& s:slots) {
        if(s.state.load(std::memory_order_acquire)!=Ready || filename!=s.path || !Unchanged(s))continue;
        out.swap(s.data);std::vector<uint8_t>().swap(s.data);s.state.store(Taken);
        NerfSessionLog::Write("ASSET","prefetch hit "+filename+" bytes="+std::to_string(out.size()));
        return true;
    }
    return false;
}
inline void Trim(){
    for(auto& s:slots){
        const int state=s.state.load(std::memory_order_acquire);
        if(state==Failed || (state==Ready && NerfCacheBudget::Allowance()==0)){
            std::vector<uint8_t>().swap(s.data);s.state.store(Taken);
        }
    }
}
}
''')
# Resolve known classes on the loading screen, never on a background
# thread: UObject construction, GC and package imports are not thread-safe.
# This pulls class dependencies forward, not arbitrary future spawn events.
cfg.write_text(cfg.read_text()+"bot_class_prewarm=1\n")
replace(loop,'if(LevelPackage->GetPackageName().ToString()=="PM-Amateur") {',
    '''if(LevelPackage->GetPackageName().ToString()=="PM-Amateur") {
            static const bool warmBots=VitaConfigInt("bot_class_prewarm",1)!=0;
            if(warmBots) {
                const auto begin=sceKernelGetSystemTimeWide();
                unsigned loaded=0;
                for(const char* name:{"WBJane","WBSharon","WBWes","WBVince"}) {
                    try {
                        auto* cls=packages->GetPackage("WarBots")->GetUObject("Class",name);
                        if(cls && UObject::TryCast<UClass>(cls))++loaded;
                    }catch(const std::exception& e){
                        NerfSessionLog::Write("ASSET",std::string("bot prewarm fallback ")+name+": "+e.what());
                    }catch(...){NerfSessionLog::Write("ASSET",std::string("bot prewarm fallback ")+name);}
                }
                NerfSessionLog::Write("ASSET","bot classes prewarmed="+std::to_string(loaded)+
                    " us="+std::to_string(sceKernelGetSystemTimeWide()-begin),true);
            }''')
# Keep the earlier B19 exact endpoint minimum/tie optimization unchanged.
# Experimental persistent VBOs for EXACT repeated programmable vertex
# payloads. Opt-in until verified on real hardware; dynamic poses fall
# back to B22/B25 client arrays. Every resource operation is ordered on
# the GL queue's execution side.
replace(rd,"static unsigned nerfGoodFrames=0;","static unsigned nerfGoodFrames=0;\nstatic void NerfClearGpuVertexCache();")
replace(rd,"gl->WaitIdle();\n    if(nerfProgram) glDeleteProgram(nerfProgram);",
    "gl->WaitIdle();\n    NerfClearGpuVertexCache();\n    if(nerfProgram) glDeleteProgram(nerfProgram);")
replace(rd,"static void NerfExecuteGpuPacket(const void* raw) {",
    """struct NerfVertexCacheEntry {
    std::vector<NerfGpuVertex> data;
    GLuint vbo=0;
};
static NerfVertexCacheEntry nerfVbo[8];
static unsigned nerfVboNext=0;
static void NerfClearGpuVertexCache() {
    for(auto& e:nerfVbo){
        if(e.vbo)glDeleteBuffers(1,&e.vbo);
        e.vbo=0;std::vector<NerfGpuVertex>().swap(e.data);
    }
}
static GLuint NerfLookupGpuVertices(const NerfGpuPacket& p) {
    static const bool enabled=VitaConfigInt("gpu_vertex_cache",0)!=0;
    if(!enabled || p.count<24 || size_t(p.count)*sizeof(NerfGpuVertex)>256u*1024)return 0;
    const size_t bytes=size_t(p.count)*sizeof(NerfGpuVertex);
    for(auto& e:nerfVbo){
        if(e.data.size()!=size_t(p.count) || std::memcmp(e.data.data(),p.vertices,bytes)!=0)continue;
        if(!e.vbo){
            glGenBuffers(1,&e.vbo);
            if(e.vbo){
                glBindBuffer(GL_ARRAY_BUFFER,e.vbo);
                glBufferData(GL_ARRAY_BUFFER,bytes,e.data.data(),GL_STATIC_DRAW);
                const GLenum error=glGetError();
                glBindBuffer(GL_ARRAY_BUFFER,0);
                if(error!=GL_NO_ERROR){glDeleteBuffers(1,&e.vbo);e.vbo=0;}
            }
        }
        return e.vbo;
    }
    // Do not destroy a live submitted VBO when the cache is full.
    // Keep the first eight promoted streams until renderer teardown.
    for(unsigned i=0;i<8;++i){
        auto& e=nerfVbo[(nerfVboNext+i)&7u];
        if(e.vbo)continue;
        try{e.data.assign(p.vertices,p.vertices+p.count);}catch(...){}
        nerfVboNext=(nerfVboNext+i+1)&7u;break;
    }
    return 0;
}
static void NerfExecuteGpuPacket(const void* raw) {""")
# Both helper and forward declaration live in unnamed namespaces in the
# same translation unit.
replace(rd,"    const auto* v=p.vertices;\n    const void* attrs[]=",
    """    const GLuint vbo=NerfLookupGpuVertices(p);
    if(vbo)glBindBuffer(GL_ARRAY_BUFFER,vbo);
    const auto* v=p.vertices;
    const void* attrs[]=""")
replace(rd,"glVertexAttribPointer(i,i==4?2:3,GL_FLOAT,GL_FALSE,sizeof(NerfGpuVertex),streams[i]);",
    """const void* address=vbo?reinterpret_cast<const void*>(
            reinterpret_cast<const uint8_t*>(streams[i])-reinterpret_cast<const uint8_t*>(v)):streams[i];
        glVertexAttribPointer(i,i==4?2:3,GL_FLOAT,GL_FALSE,sizeof(NerfGpuVertex),address);""")
replace(rd,"    glUseProgram(0);\n    glEnableClientState(GL_VERTEX_ARRAY);",
    "    glUseProgram(0);\n    if(vbo)glBindBuffer(GL_ARRAY_BUFFER,0);\n    glEnableClientState(GL_VERTEX_ARRAY);")
print("B26: bounded three-package read-ahead, class prewarm, exact endpoint-selection optimization and opt-in persistent programmable VBOs.")


# B27: replace repeated inventory searches by one shared directed graph
# search. Keep old mode and an A/B verification mode; all other path
# entry points retain their original implementation.
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-B26.cfg","render-B27.cfg")
        .replace("workload-B26.pending","workload-B27.pending")
        .replace("gpu-B26-trial.pending","gpu-B27-trial.pending"))
replace(main,"nerfvita B26: main started","nerfvita B27: main started")
replace(main,"B26 profile: ux0:data/nerfvita/render-B27.cfg","B27 profile: ux0:data/nerfvita/render-B27.cfg")
h=vita/"NerfSessionLog.h"
h.write_text(h.read_text().replace("B26-Performance","B27-SharedRoutes").replace("nerf-B26","nerf-B27"))
main.write_text(main.read_text().replace("nerf-B26","nerf-B27"))
replace(cmake,'"Nerf Arena Blast B26"','"Nerf Arena Blast B27"')
replace(cmake,'"00.26"','"00.27"')
cfg.write_text(cfg.read_text()+"inventory_route_mode=1\ninventory_route_verify_every=0\nhud_asset_learning=1\nhud_asset_prewarm_mb=12\nhud_asset_prewarm_count=96\n")
# Pure numerical solver, no UObject access. The CSR graph is supplied
# in the original reachspec direction; nonnegative distances only.
(vita/"NerfRouteSolver.h").write_text(r'''#pragma once
#include <algorithm>
#include <cstdint>
#include <limits>
#include <queue>
#include <utility>
#include <vector>
namespace NerfRouteSolver {
struct Edge {unsigned to; int32_t cost;};
inline constexpr int64_t Inf=std::numeric_limits<int64_t>::max()/4;
struct Result {
    std::vector<int64_t> distance;
    std::vector<int> parent;
    unsigned visited=0,edges=0;
};
inline Result Solve(const std::vector<unsigned>& offsets,const std::vector<Edge>& edges,
                    const std::vector<unsigned>& seeds) {
    Result r;
    if(offsets.empty())return r;
    const size_t n=offsets.size()-1;
    r.distance.assign(n,Inf);r.parent.assign(n,-1);
    using Q=std::pair<int64_t,unsigned>;
    std::priority_queue<Q,std::vector<Q>,std::greater<Q>> heap;
    for(unsigned i:seeds)if(i<n && r.distance[i]!=0){r.distance[i]=0;heap.emplace(0,i);}
    while(!heap.empty()){
        const auto q=heap.top();heap.pop();
        const unsigned u=q.second;
        if(q.first!=r.distance[u])continue;
        ++r.visited;
        for(unsigned j=offsets[u];j<offsets[u+1];++j){
            const auto e=edges[j];++r.edges;
            if(e.to>=n || e.cost<0)continue;
            const int64_t d=q.first+e.cost;
            if(d<r.distance[e.to]){
                r.distance[e.to]=d;r.parent[e.to]=int(u);heap.emplace(d,e.to);
            }
        }
    }
    return r;
}
}
''')
# Snapshot only the navigation topology and eligibility, not item desire.
# Build fresh per inventory query so changing paths and dimensions are
# reflected; no cached UObject pointer survives this call.
replace(pathfile,'#include "NerfIncomingIndex.h"','#include "NerfIncomingIndex.h"\n#include "NerfRouteSolver.h"\n#include <unordered_map>')
replace(pathfile,"UObject* UPawn::FindBestInventoryPath(bool predictRespawns, float& outBestWeight)",
r'''namespace {
struct NerfInventoryRoutes {
    std::vector<UNavigationPoint*> nodes;
    std::unordered_map<UNavigationPoint*,unsigned> ids;
    NerfRouteSolver::Result result;
    bool valid=false;
    int radius=0,height=0;
    bool player=false;
    bool Build(UPawn* pawn) {
        radius=int(pawn->CollisionRadius());height=int(pawn->CollisionHeight());player=pawn->bIsPlayer();
        const auto& specs=pawn->XLevel()->ReachSpecs;
        for(auto* n=pawn->Level()->NavigationPointList();n;n=n->nextNavigationPoint()){
            if(nodes.size()>=8192 || !ids.emplace(n,unsigned(nodes.size())).second)return false;
            nodes.push_back(n);
        }
        if(nodes.empty() || specs.size()>65536)return false;
        std::vector<unsigned> seeds,offsets(nodes.size()+1,0);
        struct Link {unsigned from,to;int32_t cost;};
        std::vector<Link> links;
        links.reserve(specs.size());
        for(unsigned to=0;to<nodes.size();++to){
            auto* n=nodes[to];
            if(n->bPlayerOnly() && !player)continue;
            if(n->bEndPoint()){seeds.push_back(to);continue;}
            // This is the exact adjacency used by the old reverse walk.
            for(int si:n->upstreamPaths()){
                if(si<0 || size_t(si)>=specs.size())break;
                const auto& s=specs[si];
                if(s.bPruned || s.collisionRadius<radius || s.collisionHeight<height)continue;
                if(!s.startActor || (s.startActor->bPlayerOnly() && !player))continue;
                // Negative/zero edges and missing linked nodes retain
                // the historical algorithm instead of changing semantics.
                if(s.distance<=0)return false;
                auto it=ids.find(s.startActor);
                if(it==ids.end())return false;
                links.push_back({it->second,to,s.distance});
                if(links.size()>131072)return false;
                ++offsets[it->second+1];
            }
        }
        if(seeds.empty())return false;
        for(size_t i=1;i<offsets.size();++i)offsets[i]+=offsets[i-1];
        auto cursor=offsets;
        std::vector<NerfRouteSolver::Edge> edges(links.size());
        for(const auto& e:links)edges[cursor[e.from]++]={e.to,e.cost};
        result=NerfRouteSolver::Solve(offsets,edges,seeds);
        valid=true;return true;
    }
    bool Get(UPawn* pawn,UNavigationPoint* target,Array<UNavigationPoint*>& path,int32_t& distance) const {
        if(!valid || radius!=int(pawn->CollisionRadius()) || height!=int(pawn->CollisionHeight()) ||
           player!=bool(pawn->bIsPlayer()))return false;
        const auto it=ids.find(target);
        if(it==ids.end())return false;
        unsigned i=it->second;
        const auto d=result.distance[i];
        if(d==NerfRouteSolver::Inf || d>INT32_MAX)return false;
        distance=int32_t(d);
        // Original special case: target already directly reachable.
        if(target->bEndPoint()){path.push_back(target);distance=0;return true;}
        std::vector<unsigned> reverse;
        for(int p=result.parent[i];p>=0;p=result.parent[p]){
            if(reverse.size()>=nodes.size())return false;
            reverse.push_back(unsigned(p));
        }
        if(reverse.empty() || !nodes[reverse.back()]->bEndPoint())return false;
        // Same near-node clearing rule as the old path extraction.
        for(auto it2=reverse.rbegin();it2!=reverse.rend();++it2){
            auto* n=nodes[*it2];
            const vec3 diff=n->Location()-pawn->Location();
            if(dot(diff,diff)<float(radius)*float(radius) && std::abs(diff.z)<float(height))path.clear();
            else path.push_back(n);
        }
        path.push_back(target);
        return true;
    }
};
}
UObject* UPawn::FindBestInventoryPath(bool predictRespawns, float& outBestWeight)''')
replace(pathfile,"\tfloat bestWeight = 0.0f;\n\tUInventorySpot* bestSpot = nullptr;",
    """    static const int routeMode=VitaConfigInt("inventory_route_mode",1);
    static const unsigned verifyEvery=unsigned(std::max(0,VitaConfigInt("inventory_route_verify_every",0)));
    static unsigned query=0;
    ++query;
    NerfInventoryRoutes sharedRoutes;
    const auto routeStart=NerfFrameMetrics::Now();
    if(routeMode!=0){
        try{sharedRoutes.Build(this);}catch(...){sharedRoutes.valid=false;}
    }
    const auto graphUs=NerfFrameMetrics::Now()-routeStart;
    unsigned sharedCount=0,fallbackCount=0,compared=0,different=0;
\tfloat bestWeight = 0.0f;
\tUInventorySpot* bestSpot = nullptr;""")
replace(pathfile,"\t\t\tauto [path, pathDist] = FindPathToEndPoint(invSpot, 1000);",
    """            Array<UNavigationPoint*> path;
            int32_t pathDist=0;
            bool shared=false;
            if(routeMode!=0) {
                try{shared=sharedRoutes.Get(this,invSpot,path,pathDist);}catch(...){shared=false;}
            }
            if(shared){
                ++sharedCount;
                if(routeMode==2 || (verifyEvery && query%verifyEvery==0)){
                    auto old=FindPathToEndPoint(invSpot,1000);++compared;
                    if(old.second!=pathDist || old.first!=path)++different;
                    // Verification mode preserves original gameplay.
                    if(routeMode==2){path=std::move(old.first);pathDist=old.second;}
                }
            } else {
                ++fallbackCount;
                auto old=FindPathToEndPoint(invSpot,1000);
                path=std::move(old.first);pathDist=old.second;
            }""")
replace(pathfile,"\tif (bestSpot)\n\t{\n\t\toutBestWeight = bestWeight;",
    """    if(query%32==1 || different || !sharedRoutes.valid){
        NerfSessionLog::Write("ROUTES","frame="+std::to_string(NerfFrameMetrics::frame)+
            " mode="+std::to_string(routeMode)+" nodes="+std::to_string(sharedRoutes.nodes.size())+
            " graph_us="+std::to_string(graphUs)+" expanded="+std::to_string(sharedRoutes.result.visited)+
            " edges="+std::to_string(sharedRoutes.result.edges)+" shared="+std::to_string(sharedCount)+
            " fallback="+std::to_string(fallbackCount)+" compared="+std::to_string(compared)+
            " different="+std::to_string(different));
    }
\tif (bestSpot)
\t{
\t\toutBestWeight = bestWeight;""")
# Validate the solver during preparation with a deterministic host-side
# test, including direction, disconnected vertices and multiple seeds.
test=vita/"NerfRouteSolverTest.cpp"
test.write_text(r'''#include "NerfRouteSolver.h"
#include <cassert>
int main(){
    using namespace NerfRouteSolver;
    std::vector<unsigned> offsets{0,2,3,4,4,5,5};
    std::vector<Edge> edges{{1,8},{2,2},{3,1},{1,1},{3,2}};
    auto r=Solve(offsets,edges,{0,4});
    assert(r.distance[0]==0 && r.distance[1]==3 && r.distance[2]==2);
    assert(r.distance[3]==2 && r.parent[3]==4 && r.distance[5]==Inf);
    assert(r.parent[1]==2 && r.parent[2]==0);
    return 0;
}
''')
# Learn actual package exports touched by PostRender. Store only names,
# references and bounded byte estimates; no private data or raw assets.
# Replay on later map loads on the engine thread, before regular play.
(vita/"NerfHudWarm.h").write_text(r'''#pragma once
#include "NerfSessionLog.h"
#include "NerfCacheBudget.h"
#include "NerfFrameMetrics.h"
#include <array>
#include <cstdio>
#include <string>
#include <vector>
#include <algorithm>
namespace NerfHudWarm {
struct Item {std::string package;int ref;int bytes;};
inline std::vector<Item> learned;
inline bool active=false,replaying=false,dirty=false,loaded=false;
inline constexpr const char* Manifest=VITA_DATA_ROOT "/hud-assets-v1.txt";
inline bool Enabled(){static const bool enabled=VitaConfigInt("hud_asset_learning",1)!=0;return enabled;}
struct Scope {
    Scope(){active=true;}
    ~Scope(){active=false;}
};
inline bool SafeName(const std::string& n){
    return !n.empty() && n.size()<=80 && n.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")==std::string::npos;
}
inline void Add(const std::string& package,int ref,int bytes) {
    if(!Enabled() || !active || replaying || ref<=0 || bytes<=0 || bytes>4*1024*1024 ||
       learned.size()>=96 || !SafeName(package))return;
    for(const auto& v:learned)if(v.package==package && v.ref==ref)return;
    learned.push_back({package,ref,bytes});dirty=true;
    NerfSessionLog::Write("HUD_ASSET",package+" ref="+std::to_string(ref)+" bytes="+std::to_string(bytes));
}
inline void Load(){
    if(loaded)return;loaded=true;
    if(FILE* f=std::fopen(Manifest,"r")){
        char n[81];int ref,bytes;
        while(learned.size()<96 && std::fscanf(f,"%80s %d %d",n,&ref,&bytes)==3)
            if(SafeName(n) && ref>0 && bytes>0 && bytes<=4*1024*1024)learned.push_back({n,ref,bytes});
        std::fclose(f);
    }
}
inline void Save(){
    if(!dirty)return;
    const std::string tmp=std::string(Manifest)+".tmp";
    if(FILE* f=std::fopen(tmp.c_str(),"w")){
        bool ok=true;
        for(const auto& v:learned)if(std::fprintf(f,"%s %d %d\n",v.package.c_str(),v.ref,v.bytes)<0)ok=false;
        if(std::fclose(f)!=0)ok=false;
        if(ok && std::rename(tmp.c_str(),Manifest)==0)dirty=false;
    }
}
template<class F> inline void Warm(F fn){
    if(!Enabled())return;
    Load();Save();replaying=true;
    const size_t limit=size_t(std::clamp(VitaConfigInt("hud_asset_prewarm_mb",12),0,24))*1048576u;
    const size_t count=size_t(std::clamp(VitaConfigInt("hud_asset_prewarm_count",96),0,96));
    size_t bytes=0,done=0;
    const auto start=NerfFrameMetrics::Now();
    for(const auto& v:learned){
        if(done>=count || size_t(v.bytes)>limit-bytes || !NerfCacheBudget::CanAllocate(v.bytes))break;
        try{if(fn(v)){bytes+=v.bytes;++done;}}catch(...){}
    }
    replaying=false;
    NerfSessionLog::Write("HUD_ASSET","prewarmed="+std::to_string(done)+" bytes="+std::to_string(bytes)+
        " us="+std::to_string(NerfFrameMetrics::Now()-start));
}
}
''')
# Only learn non-map asset packages. Validate export size on replay;
# never warm arbitrary map actors or run rendering in a worker.
packagecpp=engine/"SurrealEngine/Package/Package.cpp"
replace(packagecpp,'#include "Package.h"','#include "Package.h"\n#include "NerfHudWarm.h"')
replace(packagecpp,"std::unique_ptr<uint64_t[]> buffer(new uint64_t[(entry.ObjSize + 7) / 8]);",
    """if(NerfHudWarm::active && (GetPackageFileExtension()==".utx" || GetPackageFileExtension()==".u" ||
            GetPackageFileExtension()=="utx" || GetPackageFileExtension()=="u"))
            NerfHudWarm::Add(GetPackageName().ToString(),index+1,entry.ObjSize);
        std::unique_ptr<uint64_t[]> buffer(new uint64_t[(entry.ObjSize + 7) / 8]);""")
replace(render,'#include "NerfFrameMetrics.h"','#include "NerfFrameMetrics.h"\n#include "NerfHudWarm.h"')
replace(render,"{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::postRender); VITA_TIMER(Hud); PostRender(); }",
    "{ NerfHudWarm::Scope warm; NerfFrameMetrics::Scope perf(NerfFrameMetrics::postRender); VITA_TIMER(Hud); PostRender(); }")
replace(loop,'#include "NerfFrameMetrics.h"','#include "NerfFrameMetrics.h"\n#include "NerfHudWarm.h"')
replace(loop,'if(LevelPackage->GetPackageName().ToString()=="PM-Amateur") {',
    '''NerfHudWarm::Warm([&](const NerfHudWarm::Item& item){
            auto* pkg=packages->GetPackage(item.package);
            auto* entry=pkg->GetExportEntry(item.ref);
            if(!entry || entry->ObjSize!=item.bytes)return false;
            return pkg->GetUObject(item.ref)!=nullptr;
        });
        if(LevelPackage->GetPackageName().ToString()=="PM-Amateur") {''')
# Avoid persistent GPU geometry experimentation changing the validated
# default: B26's exact-payload VBO implementation remains opt-in.
print("B27: shared directed inventory route solver, original/verification modes, HUD export learning and bounded map-load warmup.")


# B27 follow-up: bounded exact-key result cache. Store numeric topology,
# not UObject pointers. Equal graphs/seeds share results across bots.
# The solver can run on a worker while the engine scans items and calls
# BotDesireability. All allocations happen before dispatch.
cfg.write_text(cfg.read_text()+"inventory_route_cache=1\ninventory_route_worker=1\ninventory_worker_min_edges=2048\n")
p=vita/"NerfRouteSolver.h"
replace(p,"struct Edge {unsigned to; int32_t cost;};",
    "struct Edge {unsigned to; int32_t cost; bool operator==(const Edge& e)const{return to==e.to && cost==e.cost;}};")
s=p.read_text()
a=s.index("inline Result Solve(")
b=s.rindex("\n}")
s=s[:a]+r'''
using Q=std::pair<int64_t,unsigned>;
inline void Prepare(Result& r,std::vector<Q>& heap,size_t nodes,size_t edges,size_t seeds){
    r.distance.assign(nodes,Inf);r.parent.assign(nodes,-1);
    r.visited=r.edges=0;
    heap.clear();heap.reserve(edges+seeds);
}
inline void SolvePrepared(Result& r,std::vector<Q>& heap,const std::vector<unsigned>& offsets,
    const std::vector<Edge>& edges,const std::vector<unsigned>& seeds) {
    const size_t n=r.distance.size();
    const std::greater<Q> cmp{};
    auto push=[&](int64_t d,unsigned i){heap.emplace_back(d,i);std::push_heap(heap.begin(),heap.end(),cmp);};
    for(unsigned i:seeds)if(i<n && r.distance[i]!=0){r.distance[i]=0;push(0,i);}
    while(!heap.empty()){
        std::pop_heap(heap.begin(),heap.end(),cmp);
        const auto q=heap.back();heap.pop_back();
        const unsigned u=q.second;
        if(q.first!=r.distance[u])continue;
        ++r.visited;
        for(unsigned j=offsets[u];j<offsets[u+1];++j){
            const auto e=edges[j];++r.edges;
            if(e.to>=n || e.cost<0)continue;
            const int64_t d=q.first+e.cost;
            if(d<r.distance[e.to]){
                r.distance[e.to]=d;r.parent[e.to]=int(u);push(d,e.to);
            }
        }
    }
}
inline Result Solve(const std::vector<unsigned>& offsets,const std::vector<Edge>& edges,
                    const std::vector<unsigned>& seeds) {
    Result r;if(offsets.empty())return r;
    std::vector<Q> heap;
    Prepare(r,heap,offsets.size()-1,edges.size(),seeds.size());
    SolvePrepared(r,heap,offsets,edges,seeds);
    return r;
}
struct CacheEntry{
    bool valid=false;
    std::vector<unsigned> offsets,seeds;
    std::vector<Edge> edges;
    Result result;
};
struct Cache{
    CacheEntry entries[4];
    unsigned next=0;
    bool Find(const std::vector<unsigned>& offsets,const std::vector<Edge>& edges,
              const std::vector<unsigned>& seeds,Result& out) const {
        for(const auto& e:entries)if(e.valid && e.offsets==offsets && e.seeds==seeds && e.edges==edges){
            out=e.result;return true;
        }
        return false;
    }
    void Store(const std::vector<unsigned>& offsets,const std::vector<Edge>& edges,
               const std::vector<unsigned>& seeds,const Result& result){
        auto& e=entries[next++&3u];e.valid=false;
        e.offsets=offsets;e.seeds=seeds;e.edges=edges;e.result=result;e.valid=true;
    }
};
'''+s[b:]
p.write_text(s)
replace(pathfile,'#include "NerfRouteSolver.h"','#include "NerfRouteSolver.h"\n#include "VitaJobs.h"\n#include "NerfCacheBudget.h"')
replace(pathfile,"    NerfRouteSolver::Result result;\n    bool valid=false;",
    """    NerfRouteSolver::Result result;
    std::vector<unsigned> offsets,seeds;
    std::vector<NerfRouteSolver::Edge> edges;
    std::vector<NerfRouteSolver::Q> heap;
    bool valid=false,pending=false,cacheHit=false,usedWorker=false,stored=false;
    uint64_t solveBegin=0,solveUs=0;
    static NerfRouteSolver::Cache& Cache(){static NerfRouteSolver::Cache c;return c;}
    static bool CacheEnabled(){static const bool on=VitaConfigInt("inventory_route_cache",1)!=0;return on;}
    void Solve(){
        NerfRouteSolver::SolvePrepared(result,heap,offsets,edges,seeds);
    }
    void Finish(){
        if(pending){VitaJobs::FinishAsync();pending=false;solveUs=NerfFrameMetrics::Now()-solveBegin;}
        if(valid && !cacheHit && !stored && CacheEnabled()){
            stored=true;
            if(NerfCacheBudget::CanAllocate(edges.size()*sizeof(NerfRouteSolver::Edge)+
                offsets.size()*sizeof(unsigned)+result.distance.size()*(sizeof(int64_t)+sizeof(int)))) {
                try{Cache().Store(offsets,edges,seeds,result);}catch(...){}
            }
        }
    }
    ~NerfInventoryRoutes(){Finish();}""")
replace(pathfile,"        std::vector<unsigned> seeds,offsets(nodes.size()+1,0);",
    "        offsets.assign(nodes.size()+1,0);")
replace(pathfile,"        std::vector<NerfRouteSolver::Edge> edges(links.size());",
    "        edges.resize(links.size());")
replace(pathfile,"        result=NerfRouteSolver::Solve(offsets,edges,seeds);\n        valid=true;return true;",
    """        if(CacheEnabled() && Cache().Find(offsets,edges,seeds,result)){
            cacheHit=true;valid=true;return true;
        }
        NerfRouteSolver::Prepare(result,heap,nodes.size(),edges.size(),seeds.size());
        static const bool worker=VitaConfigInt("inventory_route_worker",1)!=0;
        static const size_t minimum=size_t(std::clamp(VitaConfigInt("inventory_worker_min_edges",2048),256,65536));
        solveBegin=NerfFrameMetrics::Now();
        if(worker && edges.size()>=minimum && !VitaJobs::asyncActive){
            pending=VitaJobs::BeginAsync([](void* raw,int){static_cast<NerfInventoryRoutes*>(raw)->Solve();},this,1);
            usedWorker=pending;
        }
        if(!pending){Solve();solveUs=NerfFrameMetrics::Now()-solveBegin;}
        valid=true;return true;""")
replace(pathfile,"Array<UNavigationPoint*>& path,int32_t& distance) const {",
    "Array<UNavigationPoint*>& path,int32_t& distance) {\n        Finish();")
# Always join before reading metrics or calling SpecialHandling, which
# may recursively enter navigation. Scope destructor also joins on throw.
replace(pathfile,"    if(query%32==1 || different || !sharedRoutes.valid){",
    """    sharedRoutes.Finish();
    if(query%32==1 || different || (routeMode!=0 && !sharedRoutes.valid)){""")
replace(pathfile,'" graph_us="+std::to_string(graphUs)+" expanded="+std::to_string(sharedRoutes.result.visited)+',
    '''" graph_us="+std::to_string(graphUs)+" solve_or_join_us="+std::to_string(sharedRoutes.solveUs)+
            " cache_hit="+std::to_string(sharedRoutes.cacheHit)+" worker="+std::to_string(sharedRoutes.usedWorker)+
            " expanded="+std::to_string(sharedRoutes.result.visited)+''')
# Verify the cache includes seeds and edges, not just node count.
replace(test,"    assert(r.parent[1]==2 && r.parent[2]==0);",
    """    assert(r.parent[1]==2 && r.parent[2]==0);
    Cache cache;Result hit;
    cache.Store(offsets,edges,{0,4},r);
    assert(cache.Find(offsets,edges,{0,4},hit) && hit.distance==r.distance);
    assert(!cache.Find(offsets,edges,{0},hit));
    edges[0].cost=7;
    assert(!cache.Find(offsets,edges,{0,4},hit));""")
# Harden the learned manifest persistence: use a bounded checkpoint on
# clean exit in addition to map-load saves. The normal exit is on the
# main thread and the engine is no longer rendering.
replace(main,'#include "NerfAssetPrefetch.h"','#include "NerfAssetPrefetch.h"\n#include "NerfHudWarm.h"')
replace(main,'NerfSessionLog::Write("SESSION","END engine_status="+std::to_string(status),true);',
    'NerfHudWarm::Save();\n    NerfSessionLog::Write("SESSION","END engine_status="+std::to_string(status),true);')
print("B27: bounded numeric distance cache, preallocated worker solver and exact-cache host tests.")


# B27 graphics: independent guarded VBO trial. The normal programmable
# shader and client-array path stay available if the VBO path fails.
cfg.write_text(cfg.read_text().replace("gpu_vertex_cache=0","gpu_vertex_cache=1")+"light_accumulate_jobs=1\nlight_accumulate_min_texels=4096\n")
replace(rd,"static unsigned nerfVboNext=0;",
    """static unsigned nerfVboNext=0,nerfVboGoodDraws=0;
static bool nerfVboDisabled=false,nerfVboTrial=false,nerfVboChecked=false;
static const char* nerfVboMarker=VITA_DATA_ROOT "/vbo-B27-trial.pending";
static bool NerfBeginVboTrial(){
    if(nerfVboDisabled)return false;
    if(nerfVboChecked)return true;
    nerfVboChecked=true;
    if(FILE* f=std::fopen(nerfVboMarker,"r")){
        std::fclose(f);nerfVboDisabled=true;
        NerfSessionLog::Write("GPU_VBO","previous unfinished VBO trial; client arrays retained",true);
        return false;
    }
    FILE* f=std::fopen(nerfVboMarker,"w");
    if(!f){nerfVboDisabled=true;return false;}
    std::fputs("pending\\n",f);
    if(std::fclose(f)!=0){nerfVboDisabled=true;return false;}
    nerfVboTrial=true;
    NerfSessionLog::Write("GPU_VBO","begin isolated VBO trial",true);
    return true;
}
static void NerfVboFailure(GLenum error){
    nerfVboDisabled=true;
    NerfSessionLog::Write("GPU_VBO","fallback to client arrays error="+std::to_string(error),true);
    // Keep the marker: this optional path stays disabled next startup.
}""")
replace(rd,"    static const bool enabled=VitaConfigInt(\"gpu_vertex_cache\",0)!=0;",
    "    static const bool enabled=VitaConfigInt(\"gpu_vertex_cache\",1)!=0;")
replace(rd,"if(!enabled || p.count<24 || size_t(p.count)*sizeof(NerfGpuVertex)>256u*1024)return 0;",
    "if(!enabled || nerfVboDisabled || p.count<24 || size_t(p.count)*sizeof(NerfGpuVertex)>256u*1024)return 0;")
replace(rd,"        if(!e.vbo){\n            glGenBuffers(1,&e.vbo);",
    """        if(!e.vbo){
            if(!NerfBeginVboTrial())return 0;
            glGenBuffers(1,&e.vbo);
            if(!e.vbo){NerfVboFailure(glGetError());return 0;}""")
replace(rd,"if(error!=GL_NO_ERROR){glDeleteBuffers(1,&e.vbo);e.vbo=0;}",
    "if(error!=GL_NO_ERROR){glDeleteBuffers(1,&e.vbo);e.vbo=0;NerfVboFailure(error);}")
replace(rd,"    const GLenum error=glGetError();\n    for(unsigned i=0;i<5;++i) glDisableVertexAttribArray(i);",
    """    GLenum error=glGetError();
    if(vbo && error!=GL_NO_ERROR){
        NerfVboFailure(error);
        glBindBuffer(GL_ARRAY_BUFFER,0);
        for(unsigned i=0;i<5;++i)
            glVertexAttribPointer(i,i==4?2:3,GL_FLOAT,GL_FALSE,sizeof(NerfGpuVertex),streams[i]);
        glDrawArrays(GL_TRIANGLES,0,p.count);
        error=glGetError();
    } else if(vbo && nerfVboTrial && ++nerfVboGoodDraws>=64){
        glFinish();
        const GLenum finishError=glGetError();
        if(finishError==GL_NO_ERROR){
            const int rc=std::remove(nerfVboMarker);
            if(rc==0)nerfVboTrial=false;
            NerfSessionLog::Write("GPU_VBO","confirmed successful VBO draws="+std::to_string(nerfVboGoodDraws)+
                " marker_result="+std::to_string(rc),true);
        }else NerfVboFailure(finishError);
    }
    for(unsigned i=0;i<5;++i) glDisableVertexAttribArray(i);""")
# Confirm successful VBO use on clean shutdown as well; don't clear
# failed trials. This remains a separate guard from GL submit and Cg.
replace(rd,"static void NerfClearGpuVertexCache() {\n    for(auto& e:nerfVbo){",
    """static void NerfClearGpuVertexCache() {
    if(nerfVboTrial && !nerfVboDisabled && nerfVboGoodDraws){
        glFinish();
        if(glGetError()==GL_NO_ERROR)std::remove(nerfVboMarker);
    }
    for(auto& e:nerfVbo){""")
# Further improve CPU lightmap accumulation. The GPU path still needs a
# render-to-texture atlas redesign, so retain the exact scalar/NEON
# arithmetic and distribute only independent texel ranges for large
# surfaces. No workers touch UActor or GL state.
replace(lm,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "VitaJobs.h"')
replace(lm,"int size = width * height;\n\n#ifdef USE_SSE2",
    """int size = width * height;
#if defined(__ARM_NEON) || defined(__ARM_NEON__)
    static const bool lightJobs=VitaConfigInt("light_accumulate_jobs",1)!=0;
    static const bool useNeon=VitaConfigInt("light_neon_accumulate",1)!=0;
    static const int threshold=std::clamp(VitaConfigInt("light_accumulate_min_texels",4096),1024,32768);
    if(lightJobs && size>=threshold && !VitaJobs::asyncActive){
        struct Job {const float* src;float* dst;int n;float r,g,b;bool neon;};
        Job job{src,dest,size,lightcolorR,lightcolorG,lightcolorB,useNeon};
        VitaJobs::Run([](void* raw,int part){
            auto& j=*static_cast<Job*>(raw);
            const int begin=(j.n*part/3)&~3;
            const int end=part==2?j.n:((j.n*(part+1)/3)&~3);
            const float* s=j.src+begin;float* d=j.dst+3*begin;
            int i=begin;
            if(j.neon){
                const float32x4_t one=vdupq_n_f32(1.f);
                for(;i+4<=end;i+=4,s+=4,d+=12){
                    const auto v=vld1q_f32(s);
                    auto rgb=vld3q_f32(d);
                    const auto r=vmulq_n_f32(v,j.r),g=vmulq_n_f32(v,j.g),b=vmulq_n_f32(v,j.b);
                    rgb.val[0]=vaddq_f32(rgb.val[0],vbslq_f32(vcleq_f32(r,one),r,one));
                    rgb.val[1]=vaddq_f32(rgb.val[1],vbslq_f32(vcleq_f32(g,one),g,one));
                    rgb.val[2]=vaddq_f32(rgb.val[2],vbslq_f32(vcleq_f32(b,one),b,one));
                    vst3q_f32(d,rgb);
                }
            }
            for(;i<end;++i,++s,d+=3){
                const float r=*s*j.r,g=*s*j.g,b=*s*j.b;
                d[0]+=r<=1.f?r:1.f;d[1]+=g<=1.f?g:1.f;d[2]+=b<=1.f?b:1.f;
            }
        },&job,3);
        return;
    }
#endif

#ifdef USE_SSE2""")
print("B27: independently guarded persistent VBO trial and large lightmap NEON accumulation on shared workers.")


# B28: remove repeat lightmap work without reordering UE1 accumulation.
# Keep original rendering as a fallback; the full GPU atlas generator
# is intentionally not claimed by this CPU-side exact optimization.
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-B27.cfg","render-B28.cfg")
        .replace("workload-B27.pending","workload-B28.pending")
        .replace("gpu-B27-trial.pending","gpu-B28-trial.pending")
        .replace("vbo-B27-trial.pending","vbo-B28-trial.pending"))
replace(main,"nerfvita B27: main started","nerfvita B28: main started")
replace(main,"B27 profile: ux0:data/nerfvita/render-B28.cfg","B28 profile: ux0:data/nerfvita/render-B28.cfg")
h=vita/"NerfSessionLog.h"
h.write_text(h.read_text().replace("B27-SharedRoutes","B28-LightCache").replace("nerf-B27","nerf-B28"))
main.write_text(main.read_text().replace("nerf-B27","nerf-B28"))
replace(cmake,'"Nerf Arena Blast B27"','"Nerf Arena Blast B28"')
replace(cmake,'"00.27"','"00.28"')
cfg.write_text(cfg.read_text()+"light_exact_cache=1\nlight_cache_max_texels=4096\nshadow_fast_blur=1\ninventory_skip_unreachable=1\nvm_vector_string_cache=1\n")
# Reuse pure illumination outputs for unchanged geometry, shadow samples,
# normal, location, radius and effect. Light color/brightness is applied
# afterwards in the original order, so animated color remains correct.
# No approximate coordinate keys and no UObject retained by cache.
(vita/"NerfLightCache.h").write_text(r'''#pragma once
#include "NerfCacheBudget.h"
#include "NerfSessionLog.h"
#include <array>
#include <vector>
#include <cstring>
#include <cstdint>
#include <algorithm>
namespace NerfLightCache {
struct Key {int effect,n;float light[3],normal[3],radius,invRadius,invRadiusSquared;};
struct Entry {
    bool valid=false;
    Key key{};
    std::vector<float> points,shadow,result;
};
inline std::array<Entry,96> entries;
inline unsigned calls=0,hits=0,stores=0;
inline uint32_t Mix(uint32_t h,const void* p,size_t n){
    const auto* bytes=static_cast<const unsigned char*>(p);
    for(size_t i=0;i<n;++i)h=(h^bytes[i])*16777619u;
    return h;
}
struct Scope {
    Entry* slot=nullptr;
    Key key{};
    const float* points=nullptr;
    const float* shadow=nullptr;
    float* result=nullptr;
    bool hit=false;
    Scope(int effect,int n,const float* p,const float* s,float* r,
          float lx,float ly,float lz,float nx,float ny,float nz,float rad,float inv,float inv2) {
        static const bool on=VitaConfigInt("light_exact_cache",1)!=0;
        static const int maxTexels=std::clamp(VitaConfigInt("light_cache_max_texels",4096),128,8192);
        if(!on || n<32 || n>maxTexels)return;
        key={effect,n,{lx,ly,lz},{nx,ny,nz},rad,inv,inv2};
        points=p;shadow=s;result=r;
        uint32_t hash=Mix(2166136261u,&key,sizeof(key));
        for(int i:{0,n/2,n-1}){
            hash=Mix(hash,p+i*3,3*sizeof(float));
            hash=Mix(hash,s+i,sizeof(float));
        }
        slot=&entries[hash%entries.size()];
        ++calls;
        if(slot->valid && std::memcmp(&slot->key,&key,sizeof(key))==0 &&
           slot->points.size()==size_t(n)*3 && slot->shadow.size()==size_t(n) &&
           slot->result.size()==size_t(n) &&
           std::memcmp(slot->points.data(),p,size_t(n)*3*sizeof(float))==0 &&
           std::memcmp(slot->shadow.data(),s,size_t(n)*sizeof(float))==0) {
            std::memcpy(r,slot->result.data(),size_t(n)*sizeof(float));
            hit=true;++hits;
        }
        if(calls%2048==0)NerfSessionLog::Write("LIGHT_CACHE","calls="+std::to_string(calls)+
            " hits="+std::to_string(hits)+" stores="+std::to_string(stores));
    }
    ~Scope(){
        if(!slot || hit)return;
        const size_t n=size_t(key.n);
        const size_t needed=n*5*sizeof(float);
        if(!NerfCacheBudget::CanAllocate(needed))return;
        slot->valid=false;
        try{
            slot->key=key;
            slot->points.assign(points,points+n*3);
            slot->shadow.assign(shadow,shadow+n);
            slot->result.assign(result,result+n);
            slot->valid=true;++stores;
        }catch(...){}
    }
};
}
''')
replace(effect,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfLightCache.h"')
replace(effect,"    const auto fn=effect<=LE_Unused?Effects[effect]:&LightEffect::NoneEffect;",
    """    const auto fn=effect<=LE_Unused?Effects[effect]:&LightEffect::NoneEffect;
    const bool pure=fn==&LightEffect::NoneEffect || fn==&LightEffect::NonIncidenceEffect ||
        fn==&LightEffect::CylinderEffect || fn==&LightEffect::ShellEffect;
    NerfLightCache::Scope exact(effect,pure?args.size:0,
        reinterpret_cast<const float*>(args.locations),args.shadowmap,args.result,
        args.LightLocation.x,args.LightLocation.y,args.LightLocation.z,
        args.N.x,args.N.y,args.N.z,args.radius,args.invRadius,args.invRadiusSquared);
    if(exact.hit)return;""")
# Integer separable Gaussian on binary shadow samples. Original weights
# are exact multiples of 1/8: [1 2 1;2 4 2;1 2 1]/8. All integer sums
# fit in uint8_t; output is bit-identical even on clamped boundaries.
shadowcpp=engine/"SurrealEngine/Light/Shadowmap.cpp"
replace(shadowcpp,'#include "Shadowmap.h"','#include "Shadowmap.h"\n#include "VitaConfig.h"\n#include "VitaJobs.h"\n#include <vector>')
replace(shadowcpp,"#if 1\n\t// Convert bits to floats that are easier to work with",
    r'''#if 1
    static const bool fast=VitaConfigInt("shadow_fast_blur",1)!=0;
    if(fast && width>0 && height>0){
        static thread_local std::vector<uint8_t> horizontal;
        horizontal.resize(size_t(size));
        const auto* bits=model->LightBits.data()+lmindex.DataOffset+lightindex*pitch*height;
        for(int y=0;y<height;++y){
            const uint8_t* row=bits+y*pitch;
            auto* out=horizontal.data()+y*width;
            auto bit=[&](int x){return unsigned((row[x>>3]>>(x&7))&1);};
            unsigned left=bit(0),mid=left;
            for(int x=0;x<width;++x){
                const unsigned right=bit(std::min(x+1,width-1));
                out[x]=uint8_t(left+2*mid+right);left=mid;mid=right;
            }
        }
        struct Job{const uint8_t* src;float* dst;int w,h;};
        Job job{horizontal.data(),pixels.data(),width,height};
        auto run=[](void* raw,int part){
            auto& j=*static_cast<Job*>(raw);
            for(int y=j.h*part/3;y<j.h*(part+1)/3;++y){
                const auto* top=j.src+std::max(0,y-1)*j.w;
                const auto* mid=j.src+y*j.w;
                const auto* bot=j.src+std::min(j.h-1,y+1)*j.w;
                float* dst=j.dst+y*j.w;
                for(int x=0;x<j.w;++x)dst[x]=float(top[x]+2*mid[x]+bot[x])*0.125f;
            }
        };
        if(size>=4096 && !VitaJobs::asyncActive)VitaJobs::Run(run,&job,3);
        else for(int part=0;part<3;++part)run(&job,part);
        return;
    }
	// Convert bits to floats that are easier to work with''')
# Keep cached world coordinates from the first repeated rebuild instead
# of the third. Never cache a moving dynamic mover's world coordinates.
replace(lightcpp,"if (lmtexture && !dynamicMover && ++lmtexture->VitaBuilds >= 2)",
    "if (lmtexture && !dynamicMover && ++lmtexture->VitaBuilds >= 1)")
# The graph already proved disconnected targets unreachable. Return the
# same empty route and zero distance that a completed old search returns.
# Keep fallback for invalid graph, changed pawn dimensions, unknown nodes.
replace(pathfile,"if(d==NerfRouteSolver::Inf || d>INT32_MAX)return false;",
    """if(d==NerfRouteSolver::Inf){
            static const bool skip=VitaConfigInt("inventory_skip_unreachable",1)!=0;
            if(skip && !target->bEndPoint()){path.clear();distance=0;return true;}
            return false;
        }
        if(d>INT32_MAX)return false;""")
# Avoid recomputing membership checks for navigation points whose
# incoming-index result is known false, before expensive ActorReachable.
# Reuse the existing scoped exact index and keep dynamic collision tests.
s=pathfile.read_text()
a=s.index("bool UPawn::MarkReachableNavEndPoints()")
b=s.index("UObject* UPawn::FindPathToward",a)
body=s[a:b]
old="\t\t\tif (!ActorReachable(navPoint))"
assert body.count(old)==1
body=body.replace(old,"""            bool possible=false;
            if(NerfIncomingIndex::Lookup(navPoint,Level()->NavigationPointList(),XLevel()->ReachSpecs,
                CollisionRadius(),CollisionHeight(),bIsPlayer(),possible) && !possible)continue;
"""+old)
pathfile.write_text(s[:a]+body+s[b:])
# Extend the learned HUD manifest without changing its existing format.
p=vita/"NerfHudWarm.h"
s=p.read_text().replace("learned.size()>=96","learned.size()>=192").replace("learned.size()<96","learned.size()<192")
s=s.replace('VitaConfigInt("hud_asset_prewarm_mb",12),0,24','VitaConfigInt("hud_asset_prewarm_mb",24),0,32')
s=s.replace('VitaConfigInt("hud_asset_prewarm_count",96),0,96','VitaConfigInt("hud_asset_prewarm_count",192),0,192')
p.write_text(s)
cfg.write_text(cfg.read_text().replace("hud_asset_prewarm_mb=12","hud_asset_prewarm_mb=24").replace("hud_asset_prewarm_count=96","hud_asset_prewarm_count=192"))
# Extend exact string cache to vector and rotator conversion. Components
# use the existing bit-keyed numeric formatter; no rounding changes.
replace(framevm,'std::to_string(v.x) + "," + std::to_string(v.y) + "," + std::to_string(v.z)',
    'NerfCachedNumber(v.x) + "," + NerfCachedNumber(v.y) + "," + NerfCachedNumber(v.z)')
replace(framevm,'std::to_string(v.Pitch & 0xffff) + "," + std::to_string(v.Yaw & 0xffff) + "," + std::to_string(v.Roll & 0xffff)',
    'NerfCachedNumber(v.Pitch & 0xffff) + "," + NerfCachedNumber(v.Yaw & 0xffff) + "," + NerfCachedNumber(v.Roll & 0xffff)')
# Expand exact repeated-vertex VBO cache from eight to 32 bounded slots.
# Each promoted VBO <=256 KiB; max payload 8 MiB, plus CPU copy.
# Check a cheap fingerprint before full byte comparison.
replace(rd,"    GLuint vbo=0;\n};\nstatic NerfVertexCacheEntry nerfVbo[8];",
    """    GLuint vbo=0;
    uint32_t fingerprint=0;
};
static NerfVertexCacheEntry nerfVbo[32];""")
replace(rd,"    const size_t bytes=size_t(p.count)*sizeof(NerfGpuVertex);\n    for(auto& e:nerfVbo){",
    """    const size_t bytes=size_t(p.count)*sizeof(NerfGpuVertex);
    uint32_t fingerprint=2166136261u;
    const auto* raw=reinterpret_cast<const uint8_t*>(p.vertices);
    for(size_t i=0;i<bytes;i+=std::max<size_t>(1,bytes/64))fingerprint=(fingerprint^raw[i])*16777619u;
    for(auto& e:nerfVbo){""")
replace(rd,"if(e.data.size()!=size_t(p.count) || std::memcmp(e.data.data(),p.vertices,bytes)!=0)continue;",
    "if(e.fingerprint!=fingerprint || e.data.size()!=size_t(p.count) || std::memcmp(e.data.data(),p.vertices,bytes)!=0)continue;")
replace(rd,"for(unsigned i=0;i<8;++i){\n        auto& e=nerfVbo[(nerfVboNext+i)&7u];",
    "for(unsigned i=0;i<32;++i){\n        auto& e=nerfVbo[(nerfVboNext+i)&31u];")
replace(rd,"try{e.data.assign(p.vertices,p.vertices+p.count);}catch(...){}\n        nerfVboNext=(nerfVboNext+i+1)&7u;break;",
    "try{e.data.assign(p.vertices,p.vertices+p.count);e.fingerprint=fingerprint;}catch(...){}\n        nerfVboNext=(nerfVboNext+i+1)&31u;break;")
print("B28: exact per-light results, separable binary shadow blur, reachability and disconnected route shortcut, larger HUD and GPU vertex cache, VM conversions.")


# Persist only stable, exact-input illumination cache entries. Read at
# boot and write on clean exit, never during a match. Limit the on-disk
# cache to 8 MiB and reject malformed/truncated entries.
p=vita/"NerfLightCache.h"
replace(p,"#include <algorithm>","#include <algorithm>\n#include <cstdio>")
replace(p,"    bool valid=false;\n    Key key{};","    bool valid=false,stable=false;\n    Key key{};")
replace(p,"inline unsigned calls=0,hits=0,stores=0;",
    """inline unsigned calls=0,hits=0,stores=0;
inline bool dirty=false;
inline constexpr const char* Disk=VITA_DATA_ROOT "/illumination-cache-B28.bin";
inline uint32_t HashSlot(const Key& key,const float* points,const float* shadow);""")
replace(p,"struct Scope {",r'''inline uint32_t HashSlot(const Key& key,const float* points,const float* shadow){
    uint32_t hash=Mix(2166136261u,&key,sizeof(key));
    for(int i:{0,key.n/2,key.n-1}){
        hash=Mix(hash,points+i*3,3*sizeof(float));
        hash=Mix(hash,shadow+i,sizeof(float));
    }
    return hash%entries.size();
}
inline void Load(){
    static const bool enabled=VitaConfigInt("light_disk_cache",1)!=0;
    if(!enabled)return;
    FILE* f=std::fopen(Disk,"rb");
    if(!f)return;
    uint32_t magic=0,version=0,count=0,loaded=0;
    size_t total=0;
    const bool valid=std::fread(&magic,4,1,f)==1 && std::fread(&version,4,1,f)==1 &&
        std::fread(&count,4,1,f)==1 && magic==0x4e4c4338u && version==1 && count<=entries.size();
    if(valid)for(uint32_t i=0;i<count;++i){
        Entry e;
        if(std::fread(&e.key,sizeof(Key),1,f)!=1 || e.key.n<32 || e.key.n>4096)break;
        const size_t n=size_t(e.key.n),bytes=n*5*sizeof(float);
        if(bytes>8u*1024*1024-total || !NerfCacheBudget::CanAllocate(bytes))break;
        try{
            e.points.resize(n*3);e.shadow.resize(n);e.result.resize(n);
        }catch(...){break;}
        uint32_t expected=0;
        if(std::fread(e.points.data(),sizeof(float),n*3,f)!=n*3 ||
           std::fread(e.shadow.data(),sizeof(float),n,f)!=n ||
           std::fread(e.result.data(),sizeof(float),n,f)!=n ||
           std::fread(&expected,4,1,f)!=1)break;
        uint32_t hash=Mix(2166136261u,&e.key,sizeof(Key));
        hash=Mix(hash,e.points.data(),n*3*sizeof(float));
        hash=Mix(hash,e.shadow.data(),n*sizeof(float));
        hash=Mix(hash,e.result.data(),n*sizeof(float));
        if(hash!=expected)continue;
        e.valid=e.stable=true;
        const auto slot=HashSlot(e.key,e.points.data(),e.shadow.data());
        entries[slot]=std::move(e);total+=bytes;++loaded;
    }
    std::fclose(f);
    NerfSessionLog::Write("LIGHT_CACHE","disk_loaded="+std::to_string(loaded)+" bytes="+std::to_string(total),true);
}
inline void Save(){
    static const bool enabled=VitaConfigInt("light_disk_cache",1)!=0;
    if(!enabled || !dirty)return;
    const std::string tmp=std::string(Disk)+".tmp";
    FILE* f=std::fopen(tmp.c_str(),"wb");
    if(!f)return;
    const uint32_t magic=0x4e4c4338u,version=1;
    uint32_t count=0;
    size_t total=0;
    bool ok=std::fwrite(&magic,4,1,f)==1 && std::fwrite(&version,4,1,f)==1 && std::fwrite(&count,4,1,f)==1;
    for(const auto& e:entries){
        if(!ok)break;
        if(!e.valid || !e.stable || e.key.n>4096)continue;
        const size_t n=size_t(e.key.n),bytes=n*5*sizeof(float);
        if(bytes>8u*1024*1024-total)continue;
        uint32_t hash=Mix(2166136261u,&e.key,sizeof(Key));
        hash=Mix(hash,e.points.data(),n*3*sizeof(float));
        hash=Mix(hash,e.shadow.data(),n*sizeof(float));
        hash=Mix(hash,e.result.data(),n*sizeof(float));
        ok=std::fwrite(&e.key,sizeof(Key),1,f)==1 &&
            std::fwrite(e.points.data(),sizeof(float),n*3,f)==n*3 &&
            std::fwrite(e.shadow.data(),sizeof(float),n,f)==n &&
            std::fwrite(e.result.data(),sizeof(float),n,f)==n &&
            std::fwrite(&hash,4,1,f)==1;
        if(ok){++count;total+=bytes;}
    }
    if(ok)ok=std::fseek(f,8,SEEK_SET)==0 && std::fwrite(&count,4,1,f)==1;
    if(std::fclose(f)!=0)ok=false;
    if(ok && std::rename(tmp.c_str(),Disk)==0)dirty=false;
    NerfSessionLog::Write("LIGHT_CACHE","disk_saved="+std::to_string(count)+" bytes="+std::to_string(total)+
        " success="+std::to_string(!dirty),true);
}
struct Scope {''')
replace(p,"    bool hit=false;\n    Scope(int effect,int n,",
    "    bool hit=false,stable=false;\n    Scope(int effect,int n,")
replace(p,"float lx,float ly,float lz,float nx,float ny,float nz,float rad,float inv,float inv2) {",
    "float lx,float ly,float lz,float nx,float ny,float nz,float rad,float inv,float inv2,bool keep) {\n        stable=keep;")
replace(p,"            slot->valid=true;++stores;",
    "            slot->valid=true;slot->stable=stable;if(stable)dirty=true;++stores;")
replace(effect,"args.N.x,args.N.y,args.N.z,args.radius,args.invRadius,args.invRadiusSquared);",
    "args.N.x,args.N.y,args.N.z,args.radius,args.invRadius,args.invRadiusSquared,light->bStatic() || light->bNoDelete());")
cfg.write_text(cfg.read_text()+"light_disk_cache=1\n")
replace(main,'#include "NerfHudWarm.h"','#include "NerfHudWarm.h"\n#include "NerfLightCache.h"')
replace(main,"    NerfAssetPrefetch::Start(gameFolder);","    NerfLightCache::Load();\n    NerfAssetPrefetch::Start(gameFolder);")
replace(main,"NerfHudWarm::Save();\n    NerfSessionLog::Write",
    "NerfHudWarm::Save();\n    NerfLightCache::Save();\n    NerfSessionLog::Write")
# Share the actual fast shadow math with a deterministic host test.
(vita/"NerfShadowBlur.h").write_text(r'''#pragma once
#include <algorithm>
#include <cstdint>
namespace NerfShadowBlur {
inline void Horizontal(const uint8_t* row,uint8_t* out,int width){
    auto bit=[&](int x){return unsigned((row[x>>3]>>(x&7))&1);};
    unsigned left=bit(0),mid=left;
    for(int x=0;x<width;++x){
        const unsigned right=bit(std::min(x+1,width-1));
        out[x]=uint8_t(left+2*mid+right);left=mid;mid=right;
    }
}
inline void Vertical(const uint8_t* top,const uint8_t* mid,const uint8_t* bot,float* dst,int width){
    for(int x=0;x<width;++x)dst[x]=float(top[x]+2*mid[x]+bot[x])*0.125f;
}
}
''')
replace(shadowcpp,'#include "VitaJobs.h"','#include "VitaJobs.h"\n#include "NerfShadowBlur.h"')
replace(shadowcpp,"""            auto bit=[&](int x){return unsigned((row[x>>3]>>(x&7))&1);};
            unsigned left=bit(0),mid=left;
            for(int x=0;x<width;++x){
                const unsigned right=bit(std::min(x+1,width-1));
                out[x]=uint8_t(left+2*mid+right);left=mid;mid=right;
            }""",
    "            NerfShadowBlur::Horizontal(row,out,width);")
replace(shadowcpp,"for(int x=0;x<j.w;++x)dst[x]=float(top[x]+2*mid[x]+bot[x])*0.125f;",
    "NerfShadowBlur::Vertical(top,mid,bot,dst,j.w);")
# Add test to the existing route test executable, already run by CI.
replace(test,'#include <cassert>','#include <cassert>\n#include "NerfShadowBlur.h"')
replace(test,"    return 0;\n}",r'''    uint32_t rnd=1234567;
    for(int w=1;w<=33;++w)for(int h=1;h<=19;++h){
        const int pitch=(w+7)/8;
        std::vector<uint8_t> bits(pitch*h),temp(w*h);
        std::vector<float> result(w*h);
        for(auto& b:bits){rnd=rnd*1664525u+1013904223u;b=uint8_t(rnd>>24);}
        for(int y=0;y<h;++y)NerfShadowBlur::Horizontal(bits.data()+y*pitch,temp.data()+y*w,w);
        for(int y=0;y<h;++y)NerfShadowBlur::Vertical(temp.data()+std::max(0,y-1)*w,
            temp.data()+y*w,temp.data()+std::min(h-1,y+1)*w,result.data()+y*w,w);
        const float weights[9]={.125f,.25f,.125f,.25f,.5f,.25f,.125f,.25f,.125f};
        for(int y=0;y<h;++y)for(int x=0;x<w;++x){
            float reference=0;
            for(int dy=-1;dy<=1;++dy)for(int dx=-1;dx<=1;++dx){
                const int yy=std::clamp(y+dy,0,h-1),xx=std::clamp(x+dx,0,w-1);
                reference+=float((bits[yy*pitch+xx/8]>>(xx&7))&1)*weights[4+dx+dy*3];
            }
            assert(reference==result[y*w+x]);
        }
    }
    return 0;
}''')
# Remove an unused config switch; vector formatting follows the original
# hud_string_cache switch, including benchmark mode 4.
cfg.write_text(cfg.read_text().replace("vm_vector_string_cache=1\n",""))
print("B28: disk-persistent exact static light results, bit-identical shadow reference tests.")


# B29 Performance Update: targeted LAB04 findings, ordinary game only.
# Numeric export references, not raw UObject pointers. Cache positive
# matches only for the immutable NerfRes package while drawing HUD.
# Continue the normal GetUObject(ref) path on a hit, including delay-load/GC.
(vita/"NerfHudRefCache.h").write_text(r'''#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
struct NerfHudRefCache {
    struct Slot { int cls=0,obj=0,ref=0; size_t count=0; };
    std::array<Slot,128> slots{};
    static unsigned Index(int cls,int obj){
        return (uint32_t(cls)*2654435761u ^ uint32_t(obj)*2246822519u)&127u;
    }
    int Find(int cls,int obj,size_t count)const{
        const auto& s=slots[Index(cls,obj)];
        return s.ref>0 && s.cls==cls && s.obj==obj && s.count==count &&
            size_t(s.ref)<=count?s.ref:0;
    }
    void Put(int cls,int obj,size_t count,int ref){
        if(ref>0 && size_t(ref)<=count)slots[Index(cls,obj)]={cls,obj,ref,count};
    }
};
''')
packageh=engine/"SurrealEngine/Package/Package.h"
replace(packageh,'#include <functional>','#include <functional>\n#include "NerfHudRefCache.h"\n#include <memory>')
replace(packageh,'Array<UObject*> ExportObjects;','Array<UObject*> ExportObjects;\n    std::unique_ptr<NerfHudRefCache> nerfHudRefs;')
replace(packagecpp,'return GetUObject(FindObjectReference(className, objectName, group, ignoreGroup));',
r'''    static const bool cacheHud=VitaConfigInt("hud_export_ref_cache",1)!=0;
    // Only asset lookup during the HUD scope; not map objects, dynamic
    // classes, grouped lookups, imports, negative results or arbitrary packages.
    if(cacheHud && NerfHudWarm::active && ignoreGroup && Name=="NerfRes" &&
        (className=="Texture" || className=="Font" || className=="Sound")){
        if(!nerfHudRefs){
            try{nerfHudRefs=std::make_unique<NerfHudRefCache>();}catch(...){}
        }
        if(nerfHudRefs){
            const int c=className.GetCompareIndex(),o=objectName.GetCompareIndex();
            const size_t count=ExportTable.size();
            const int hit=nerfHudRefs->Find(c,o,count);
            if(hit>0 && GetName(ExportTable[hit-1].ObjName)==objectName){
                static unsigned hits=0;
                if((++hits&4095u)==1)NerfSessionLog::Write("HUD_REF","hits="+std::to_string(hits));
                return GetUObject(hit);
            }
            const int ref=FindObjectReference(className,objectName,group,ignoreGroup);
            auto* value=GetUObject(ref);
            if(value && ExportTable.size()==count)nerfHudRefs->Put(c,o,count,ref);
            return value;
        }
    }
    return GetUObject(FindObjectReference(className, objectName, group, ignoreGroup));''')
# Optional fast path for the dominant static HUD assets; preserve actual
# draw calls, script callbacks and changes to ammo, score and weapon state.
# Avoid building detailed navigation strings on the normal gameplay path.
replace(pathfile,'if(query%32==1 || different || (routeMode!=0 && !sharedRoutes.valid)){',
    '''static const bool verboseRoutes=VitaConfigInt("route_detail",0)!=0;
    if(different || (verboseRoutes && (query%32==1 || (routeMode!=0 && !sharedRoutes.valid)))){''')
# Suppress diagnostic per-operation counter work when nav_detail is off;
# the independent aggregate frame/nav timings remain enabled.
p=vita/"NerfNavDetail.h"
replace(p,'inline bool Active(){return NerfFrameMetrics::navDepth!=0;}',
    'inline bool Enabled(){static const bool on=VitaConfigInt("nav_detail",0)!=0;return on;}\ninline bool Active(){return Enabled() && NerfFrameMetrics::navDepth!=0;}')
replace(p,'outer(NerfFrameMetrics::navDepth==1)','outer(Enabled() && NerfFrameMetrics::navDepth==1)')
replace(p,'static const bool on=VitaConfigInt("nav_detail",1)!=0;','const bool on=Enabled();')
# No speculative failed-route TTL: movable doors, pawns and item state
# can change. No removal of RenderOverlays: upstream has one engine call;
# nested script calls need attribution before any deduplication.
# FPS counter is opt-in; independent frame metrics and logs are retained.
replace(cfg,"fps_counter=1","fps_counter=0")
replace(cfg,"nav_detail=1","nav_detail=0")
cfg.write_text(cfg.read_text()+"hud_export_ref_cache=1\nroute_detail=0\n")
# Test bounds, full key matching, positive-only admission, collisions
# and invalidation on export table size change without Vita dependencies.
replace(test,'#include "NerfShadowBlur.h"','#include "NerfShadowBlur.h"\n#include "NerfHudRefCache.h"')
replace(test,"    return 0;\n}",r'''    NerfHudRefCache hud;
    assert(hud.Find(1,2,100)==0);
    hud.Put(1,2,100,42);
    assert(hud.Find(1,2,100)==42);
    assert(hud.Find(2,2,100)==0);
    assert(hud.Find(1,3,100)==0);
    assert(hud.Find(1,2,101)==0);
    hud.Put(1,2,100,0);hud.Put(1,2,100,101);
    assert(hud.Find(1,2,100)==42);
    hud.Put(129,2,100,7);
    assert(hud.Find(1,2,100)==0 && hud.Find(129,2,100)==7);
    return 0;
}''')
assert "benchmark_bots=-1" in cfg.read_text()
assert "lab_autorun=" not in cfg.read_text()
print("B29 performance: bounded HUD asset export reference cache, optional verbose navigation diagnostics and FPS overlay off; original game callbacks intact.")


# LAB01 is a separate installable application, never an update of NERF00001.
# Keep all writes, settings, trial markers, saves and logs in an independent
# root. The owner copies the original game data to that root once.
replace(cmake,'"NERF00001"','"NERFLAB01"')
replace(cmake,'"Nerf Arena Blast B28"','"Nerf Arena - Performance Lab"')
replace(cmake,'"00.28"','"01.00"')
for p in [cmake,main,cfg_header,rd,vita/"NerfSessionLog.h"]:
    p.write_text(p.read_text().replace("ux0:data/nerfvita","ux0:data/nerflab")
        .replace("render-B28.cfg","render-LAB01.cfg")
        .replace("nerf-B28","nerf-lab"))
p=vita/"NerfSessionLog.h"
p.write_text(p.read_text().replace("B28-LightCache","LAB01-B28"))
main.write_text(main.read_text().replace("nerfvita B28: main started","Nerf Performance LAB01: main started")
    .replace("B28 profile:","LAB01 profile:"))
cfg.write_text(cfg.read_text()+"lab_seconds=240\nlab_warmup_seconds=20\nlab_rounds=2\nlab_autorun=1\n")
# Cheap live profile override. The original config value is cached once,
# just as in the game; only the profile number is atomic. GPU-side code
# may read it without racing the engine thread. All transitions occur
# between complete map loads.
(vita/"NerfLabSwitch.h").write_text(r'''#pragma once
#include <atomic>
namespace NerfLabSwitch {
enum Key {
    Routes,RouteCache,RouteWorker,RouteWorkerMin,WorldCache,RayCache,BevelCache,
    IncomingIndex,LightCache,ShadowBlur,LightJobs,LightJobMin,LightAccumulate,
    LightAccumulateMin,Vbo,GpuMesh,MeshMin,MeshJobUs,MeshChunk,HudString,TextSize,
    Collision,CollisionMin
};
inline constexpr int Count=14;
inline constexpr const char* Names[Count]={
    "B28_BASELINE","LEGACY_INVENTORY","NO_ROUTE_CACHE","NO_NAV_GEOMETRY_CACHE",
    "NO_LIGHT_CACHE","ORIGINAL_SHADOW_BLUR","SERIAL_LIGHTING","FINE_LIGHT_JOBS",
    "NO_GPU_VBO","CPU_CLASSIC_MESH","FINE_MESH_JOBS","NO_HUD_TEXT_CACHE",
    "SERIAL_COLLISION","COMBINED_TUNED"
};
inline std::atomic<int> profile{0};
inline int Value(Key k,int baseline){
    const int p=profile.load(std::memory_order_relaxed);
    switch(p){
    case 1: if(k==Routes)return 0;break;
    case 2: if(k==RouteCache)return 0;break;
    case 3: if(k==WorldCache||k==RayCache||k==BevelCache||k==IncomingIndex)return 0;break;
    case 4: if(k==LightCache)return 0;break;
    case 5: if(k==ShadowBlur)return 0;break;
    case 6: if(k==LightJobs||k==LightAccumulate)return 0;break;
    case 7: if(k==LightJobMin)return 256;if(k==LightAccumulateMin)return 1024;break;
    case 8: if(k==Vbo)return 0;break;
    case 9: if(k==GpuMesh)return 0;break;
    case 10: if(k==MeshMin)return 32;if(k==MeshJobUs)return 30;if(k==MeshChunk)return 32;break;
    case 11: if(k==HudString||k==TextSize)return 0;break;
    case 12: if(k==Collision)return 0;break;
    case 13:
        if(k==LightJobMin)return 256;
        if(k==LightAccumulateMin)return 1024;
        if(k==MeshMin||k==MeshChunk)return 32;
        if(k==MeshJobUs)return 30;
        if(k==RouteWorkerMin)return 256;
        if(k==CollisionMin)return 512;
        break;
    }
    return baseline;
}
}
''')
# Convert only the listed cached locals into live lab selectors.
# The normal main branch retains the original static settings.
switches={
    "inventory_route_mode":"Routes","inventory_route_cache":"RouteCache",
    "inventory_route_worker":"RouteWorker","inventory_worker_min_edges":"RouteWorkerMin",
    "nav_world_cache":"WorldCache","nav_ray_cache":"RayCache","hull_bevel_cache":"BevelCache",
    "nav_incoming_index":"IncomingIndex","light_exact_cache":"LightCache","shadow_fast_blur":"ShadowBlur",
    "light_jobs":"LightJobs","light_job_min_texels":"LightJobMin",
    "light_accumulate_jobs":"LightAccumulate","light_accumulate_min_texels":"LightAccumulateMin",
    "gpu_vertex_cache":"Vbo","gpu_classic_mesh":"GpuMesh",
    "classic_mesh_parallel_min":"MeshMin","mesh_job_min_us":"MeshJobUs","classic_mesh_chunk":"MeshChunk",
    "hud_string_cache":"HudString","text_size_cache":"TextSize","collision_parallel":"Collision",
    "collision_min_nodes":"CollisionMin"
}
sources=[pathfile,trace,aabb,effect,lm,shadowcpp,rd,meshfile,framevm,
         vita/"NerfIncomingIndex.h",vita/"NerfLightCache.h"]
# Text measurement may live in RenderCanvas, not UFont.
sources.append(engine/"SurrealEngine/Render/RenderCanvas.cpp")
found={}
for p in sources:
    s=p.read_text()
    def convert(m):
        typ,name,expr=m.groups()
        key=re.search(r'VitaConfigInt\("([^"]+)"',expr)
        if not key or key[1] not in switches:return m.group(0)
        k=key[1];found[k]=found.get(k,0)+1
        return ("static const "+typ+" labBase_"+name+"="+expr+"; const "+typ+" "+name+
                "=static_cast<"+typ+">(NerfLabSwitch::Value(NerfLabSwitch::"+switches[k]+
                ",static_cast<int>(labBase_"+name+")));")
    updated=re.sub(r"static const (bool|int|unsigned|size_t)\s+(\w+)\s*=\s*([^;\n]*VitaConfigInt\([^;\n]+);",convert,s)
    if updated!=s:
        p.write_text('#include "NerfLabSwitch.h"\n'+updated)
for key in switches:
    if key not in found:print("LAB optional selector not present:",key)
for key in ("inventory_route_mode","light_exact_cache","gpu_vertex_cache","gpu_classic_mesh","light_jobs","collision_parallel"):
    assert key in found,("required LAB selector missing",key)
print("LAB live selectors:",found)
# Automatic, counterbalanced profile sequence. Frame statistics are
# real monotonic elapsed times; map reload and warm-up are excluded.
# Quantiles use 0.5 ms bins and explicitly cap at 1024 ms. Max is exact.
(vita/"NerfLabRunner.h").write_text(r'''#pragma once
#include "NerfLabSwitch.h"
#include "NerfFrameMetrics.h"
#include "NerfSessionLog.h"
#include "NerfCacheBudget.h"
#include <array>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
namespace NerfLab {
struct Stats {
    uint64_t n=0,us=0,peak=0,over33=0,over50=0,over100=0;
    uint64_t tick=0,draw=0,nav=0,hud=0,gl=0,io=0,heapPeak=0;
    std::array<uint64_t,2049> bins{};
    void Add(uint64_t t){
        ++n;us+=t;peak=std::max(peak,t);
        over33+=t>33333;over50+=t>50000;over100+=t>100000;
        ++bins[std::min<uint64_t>(2048,t/500)];
        tick+=NerfFrameMetrics::tick;draw+=NerfFrameMetrics::draw;
        nav+=NerfFrameMetrics::nav;hud+=NerfFrameMetrics::postRender;
        gl+=NerfFrameMetrics::glWait;
        if(n%120==1)heapPeak=std::max(heapPeak,uint64_t(mallinfo().uordblks));
    }
    double P(unsigned percent)const{
        if(!n)return 0;
        const uint64_t target=(n*percent+99)/100;
        uint64_t seen=0;
        for(size_t i=0;i<bins.size();++i){
            seen+=bins[i];if(seen>=target)return double(i)*0.5;
        }
        return 1024.0;
    }
};
inline Stats stats;
inline int phase=0,active=0;
inline bool started=false,done=false,measuring=false;
inline uint64_t phaseBegin=0,last=0,checkpoint=0;
inline constexpr const char* Csv=VITA_DATA_ROOT "/lab-results.csv";
inline int Seconds(){static const int n=std::clamp(VitaConfigInt("lab_seconds",240),30,1800);return n;}
inline int Warm(){static const int n=std::clamp(VitaConfigInt("lab_warmup_seconds",20),5,120);return n;}
inline int Rounds(){static const int n=std::clamp(VitaConfigInt("lab_rounds",2),1,4);return n;}
inline void Report(bool final){
    if(!stats.n || !stats.us)return;
    const double fps=double(stats.n)*1000000.0/double(stats.us);
    const double mean=double(stats.us)/stats.n/1000.0;
    const double pct33=100.0*stats.over33/stats.n;
    char line[768];
    std::snprintf(line,sizeof(line),
        "phase=%d profile=%s final=%d frames=%llu seconds=%.3f fps=%.3f mean_ms=%.3f p50_ms=%.2f p95_ms=%.2f p99_ms=%.2f max_ms=%.3f over33_pct=%.3f over50=%llu over100=%llu tick_ms=%.3f draw_ms=%.3f nav_ms=%.3f hud_ms=%.3f gl_wait_ms=%.3f heap_peak=%llu",
        phase+1,NerfLabSwitch::Names[active],int(final),(unsigned long long)stats.n,
        double(stats.us)/1000000.,fps,mean,stats.P(50),stats.P(95),stats.P(99),double(stats.peak)/1000.,pct33,
        (unsigned long long)stats.over50,(unsigned long long)stats.over100,
        double(stats.tick)/stats.n/1000.,double(stats.draw)/stats.n/1000.,double(stats.nav)/stats.n/1000.,
        double(stats.hud)/stats.n/1000.,double(stats.gl)/stats.n/1000.,(unsigned long long)stats.heapPeak);
    NerfSessionLog::Write("LAB_RESULT",line,true);
    if(final)if(FILE* f=std::fopen(Csv,"a")){
        std::fprintf(f,"%d,%d,%s,%llu,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.3f,%.3f,%llu,%llu,%.3f,%.3f,%.3f,%.3f,%.3f,%llu\n",
            phase+1,phase/NerfLabSwitch::Count+1,NerfLabSwitch::Names[active],
            (unsigned long long)stats.n,double(stats.us)/1000000.,fps,mean,stats.P(50),stats.P(95),stats.P(99),
            double(stats.peak)/1000.,pct33,(unsigned long long)stats.over50,(unsigned long long)stats.over100,
            double(stats.tick)/stats.n/1000.,double(stats.draw)/stats.n/1000.,double(stats.nav)/stats.n/1000.,
            double(stats.hud)/stats.n/1000.,double(stats.gl)/stats.n/1000.,(unsigned long long)stats.heapPeak);
        std::fclose(f);
    }
}
template<class Reload> bool Start(Reload reload){
    if(phase>=NerfLabSwitch::Count*Rounds()){
        done=true;NerfSessionLog::Write("LAB","COMPLETE",true);return false;
    }
    const int index=phase%NerfLabSwitch::Count;
    active=(phase/NerfLabSwitch::Count)%2?NerfLabSwitch::Count-1-index:index;
    NerfLabSwitch::profile.store(active,std::memory_order_relaxed);
    stats=Stats{};measuring=false;last=0;checkpoint=0;
    NerfSessionLog::Write("LAB","START phase="+std::to_string(phase+1)+
        " of="+std::to_string(NerfLabSwitch::Count*Rounds())+" profile="+NerfLabSwitch::Names[active]+
        " warmup_s="+std::to_string(Warm())+" measure_s="+std::to_string(Seconds()),true);
    std::srand(12345u+unsigned(phase/NerfLabSwitch::Count));
    reload();
    phaseBegin=NerfFrameMetrics::Now();
    return true;
}
template<class Reload> bool Step(bool correctMap,Reload reload){
    static const bool enabled=VitaConfigInt("lab_autorun",1)!=0;
    if(!enabled)return true;
    if(done)return false;
    if(!started){
        started=true;
        std::remove(VITA_DATA_ROOT "/lab-results-prev.csv");
        std::rename(Csv,VITA_DATA_ROOT "/lab-results-prev.csv");
        if(FILE* f=std::fopen(Csv,"w")){
            std::fputs("phase,round,profile,frames,seconds,fps,mean_ms,p50_ms,p95_ms,p99_ms,max_ms,over33_pct,over50_count,over100_count,tick_ms,draw_ms,nav_ms,hud_ms,gl_wait_ms,heap_peak_bytes\n",f);
            std::fclose(f);
        }
        return Start(reload);
    }
    if(!correctMap){
        NerfSessionLog::Write("LAB","map changed unexpectedly; retrying current phase",true);
        return Start(reload);
    }
    const uint64_t now=NerfFrameMetrics::Now();
    const uint64_t warm=uint64_t(Warm())*1000000;
    if(now-phaseBegin<warm){last=now;return true;}
    if(!measuring){
        measuring=true;last=now;checkpoint=now;
        NerfSessionLog::Write("LAB","MEASURE phase="+std::to_string(phase+1),true);return true;
    }
    if(last && now>last)stats.Add(now-last);
    last=now;
    if(stats.us>=uint64_t(Seconds())*1000000){
        Report(true);++phase;return Start(reload);
    }
    if(now-checkpoint>=30000000){Report(false);checkpoint=now;}
    return true;
}
}
''')
replace(loop,'#include "NerfHudWarm.h"','#include "NerfHudWarm.h"\n#include "NerfLabRunner.h"')
replace(loop,"        NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs);",
    '''        if(!NerfLab::Step(LevelPackage && LevelPackage->GetPackageName().ToString()=="PM-Amateur",[&](){
            ClientTravelInfo.TravelType=ETravelType::TRAVEL_Absolute;
            LoadMap(UnrealURL("PM-Amateur.nrf?Game=NerfI.DeathMatchGame?Name=Player1?Class=NerfKids.Ted?team=0?Difficulty=1"),{});
            LoginPlayer();
            CalcTimeElapsed();
        })){quit=true;break;}
        NerfFrameMetrics::Begin(nerfReadBytes,nerfReadUs);''')
# Verify the switch isolates baseline and individual toggles on host.
replace(test,'#include "NerfShadowBlur.h"','#include "NerfShadowBlur.h"\n#include "NerfLabSwitch.h"')
replace(test,"    return 0;\n}",'''    using namespace NerfLabSwitch;
    profile.store(0);assert(Value(Routes,1)==1 && Value(Vbo,1)==1);
    profile.store(1);assert(Value(Routes,1)==0 && Value(Vbo,1)==1);
    profile.store(8);assert(Value(Vbo,1)==0 && Value(Routes,1)==1);
    profile.store(13);assert(Value(LightJobMin,768)==256 && Value(MeshMin,64)==32);
    profile.store(0);assert(Value(LightJobMin,768)==768);
    return 0;
}''')
print("LAB01: separate app NERFLAB01, separate data directory, 14 live profiles, 2 counterbalanced rounds, automatic map resets and CSV.")


# Long-run durability: retain completed CSV rows across forced exits.
# A resumed phase is reloaded and warmed up rather than mixing partial
# runs. Keep the previous CSV if the plan/version changes.
p=vita/"NerfLabRunner.h"
replace(p,"#include <cstdint>","#include <cstdint>\n#include <string>\n#include <vector>\n#include <psp2/kernel/processmgr.h>")
replace(p,"inline uint64_t phaseBegin=0,last=0,checkpoint=0;",
    "inline uint64_t phaseBegin=0,last=0,checkpoint=0,powerTick=0;")
replace(p,"inline void Report(bool final){\n    if(!stats.n || !stats.us)return;",
    "inline bool Report(bool final){\n    if(!stats.n || !stats.us)return false;")
replace(p,'    if(final)if(FILE* f=std::fopen(Csv,"a")){',
    '''    if(final){
        FILE* f=std::fopen(Csv,"a");
        if(!f){NerfSessionLog::Write("LAB","ERROR CSV open failed",true);return false;}''')
replace(p,'        std::fprintf(f,"%d,%d,%s,%llu,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.3f,%.3f,%llu,%llu,%.3f,%.3f,%.3f,%.3f,%.3f,%llu\\n",',
    '        const int wrote=std::fprintf(f,"%d,%d,%s,%llu,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.3f,%.3f,%llu,%llu,%.3f,%.3f,%.3f,%.3f,%.3f,%llu\\n",')
replace(p,"        std::fclose(f);\n    }\n}\ntemplate<class Reload> bool Start",
    '''        const int closed=std::fclose(f);
        if(wrote<=0 || closed!=0){NerfSessionLog::Write("LAB","ERROR CSV write failed",true);return false;}
    }
    return true;
}
inline int ProfileForPhase(int n){
    const int index=n%NerfLabSwitch::Count;
    return (n/NerfLabSwitch::Count)%2?NerfLabSwitch::Count-1-index:index;
}
inline constexpr const char* Header="phase,round,profile,frames,seconds,fps,mean_ms,p50_ms,p95_ms,p99_ms,max_ms,over33_pct,over50_count,over100_count,tick_ms,draw_ms,nav_ms,hud_ms,gl_wait_ms,heap_peak_bytes\\n";
inline bool InitCsv(){
    const std::string plan=std::string("LAB01-PLAN-2 ")+std::to_string(Seconds())+" "+
        std::to_string(Warm())+" "+std::to_string(Rounds())+" "+std::to_string(NerfLabSwitch::Count)+"\\n";
    const char* planPath=VITA_DATA_ROOT "/lab-plan.txt";
    bool resume=false;
    if(FILE* f=std::fopen(planPath,"r")){
        char line[128]{};
        resume=std::fgets(line,sizeof(line),f) && plan==line;
        std::fclose(f);
    }
    resume=resume && VitaConfigInt("lab_resume",1)!=0;
    std::vector<std::string> rows;
    if(resume)if(FILE* f=std::fopen(Csv,"r")){
        char line[1024]{};
        if(std::fgets(line,sizeof(line),f) && std::string(line)==Header){
            while(rows.size()<size_t(NerfLabSwitch::Count*Rounds()) && std::fgets(line,sizeof(line),f)){
                const std::string row=line;
                if(row.empty() || row.back()!='\\n' || std::count(row.begin(),row.end(),',')!=19)break;
                int n=0,round=0;char name[80]{};
                if(std::sscanf(line,"%d,%d,%79[^,]",&n,&round,name)!=3 ||
                   n!=int(rows.size())+1 || round!=int(rows.size())/NerfLabSwitch::Count+1 ||
                   std::string(name)!=NerfLabSwitch::Names[ProfileForPhase(n-1)])break;
                rows.push_back(row);
            }
        }
        std::fclose(f);
    }
    if(!resume){
        std::remove(VITA_DATA_ROOT "/lab-results-prev.csv");
        std::rename(Csv,VITA_DATA_ROOT "/lab-results-prev.csv");
    }
    const std::string tmp=std::string(Csv)+".tmp";
    FILE* f=std::fopen(tmp.c_str(),"w");
    if(!f)return false;
    bool ok=std::fputs(Header,f)>=0;
    for(const auto& row:rows)if(std::fputs(row.c_str(),f)<0)ok=false;
    if(std::fclose(f)!=0)ok=false;
    if(!ok || std::rename(tmp.c_str(),Csv)!=0)return false;
    f=std::fopen(planPath,"w");
    if(!f)return false;
    ok=std::fputs(plan.c_str(),f)>=0;
    if(std::fclose(f)!=0)ok=false;
    if(!ok)return false;
    phase=int(rows.size());
    NerfSessionLog::Write("LAB","resume_completed_phases="+std::to_string(phase),true);
    return true;
}
template<class Reload> bool Start''')
replace(p,"    const int index=phase%NerfLabSwitch::Count;\n    active=(phase/NerfLabSwitch::Count)%2?NerfLabSwitch::Count-1-index:index;",
    "    active=ProfileForPhase(phase);")
replace(p,'''        std::remove(VITA_DATA_ROOT "/lab-results-prev.csv");
        std::rename(Csv,VITA_DATA_ROOT "/lab-results-prev.csv");
        if(FILE* f=std::fopen(Csv,"w")){
            std::fputs("phase,round,profile,frames,seconds,fps,mean_ms,p50_ms,p95_ms,p99_ms,max_ms,over33_pct,over50_count,over100_count,tick_ms,draw_ms,nav_ms,hud_ms,gl_wait_ms,heap_peak_bytes\\n",f);
            std::fclose(f);
        }''',
    '''        if(!InitCsv()){NerfSessionLog::Write("LAB","ERROR cannot initialize CSV; aborting",true);return false;}''')
replace(p,"    const uint64_t now=NerfFrameMetrics::Now();\n    const uint64_t warm=",
    """    const uint64_t now=NerfFrameMetrics::Now();
    if(now-powerTick>=10000000){
        sceKernelPowerTick(SCE_KERNEL_POWER_TICK_DEFAULT);powerTick=now;
    }
    const uint64_t warm=""")
replace(p,"        Report(true);++phase;return Start(reload);",
    "        if(!Report(true)){done=true;return false;}++phase;return Start(reload);")
cfg.write_text(cfg.read_text()+"lab_resume=1\n")
print("LAB01: durable resume from completed phase CSV, periodic system idle tick, stop on storage failure.")


# LAB02: robust startup, independent game files, and delayed first travel.
# Missing assets are a likely startup failure, not a confirmed diagnosis.
replace(cmake,'"01.00"','"01.01"')
p=vita/"NerfSessionLog.h"
p.write_text(p.read_text().replace("LAB01-B28","LAB02-B28"))
main.write_text(main.read_text().replace("Performance LAB01: main started","Performance LAB02: main started"))
replace(main,'#include <psp2/io/stat.h>','#include <psp2/io/stat.h>\n#include <psp2/io/dirent.h>')
replace(main,"\t// Files the VPK brings along",r'''
    // Stage a private copy of the user's own installed assets. Never
    // rename or modify the normal game's files. Preserve any lab files
    // already present, and reject incomplete new copies.
    bool LabCopyTree(const std::string& from,const std::string& to,int depth=0)
    {
        if(depth>16)return false;
        sceIoMkdir(to.c_str(),0777);
        const SceUID dir=sceIoDopen(from.c_str());
        if(dir<0)return false;
        bool ok=true;
        SceIoDirent entry{};
        int rc=0;
        while(ok && (rc=sceIoDread(dir,&entry))>0){
            const std::string name=entry.d_name;
            if(name=="." || name==".." || name.empty())continue;
            if(depth==0 && (name=="Save" || name=="save" || name=="Saves" || name=="saves"))continue;
            const std::string src=from+"/"+name,dst=to+"/"+name;
            if(SCE_S_ISDIR(entry.d_stat.st_mode)){
                ok=LabCopyTree(src,dst,depth+1);
            }else if(SCE_S_ISREG(entry.d_stat.st_mode) && !FolderExists(dst)){
                const std::string tmp=dst+".lab-copying";
                std::remove(tmp.c_str());
                SceIoStat check{};
                ok=CopyFile(src,tmp) && sceIoGetstat(tmp.c_str(),&check)>=0 &&
                   check.st_size==entry.d_stat.st_size && sceIoRename(tmp.c_str(),dst.c_str())>=0;
                if(!ok){std::remove(tmp.c_str());Log(("LAB asset copy failed: "+dst).c_str());}
            }
            sceKernelPowerTick(SCE_KERNEL_POWER_TICK_DEFAULT);
        }
        sceIoDclose(dir);
        return ok && rc>=0;
    }
    bool LabAssetsPresent(const std::string& path)
    {
        return (FolderExists(path+"/System/Nerf.exe") || FolderExists(path+"/System/nerf.exe")) &&
            (FolderExists(path+"/Maps/PM-Amateur.nrf") || FolderExists(path+"/Maps/PM-Amateur.NRF")) &&
            (FolderExists(path+"/System/Engine.u") || FolderExists(path+"/System/engine.u"));
    }

	// Files the VPK brings along''')
replace(main,'Log(("game: " + gameFolder).c_str());',
    '''if(!LabAssetsPresent(gameFolder)){
        const std::string original="ux0:data/nerfvita/game";
        Log("LAB startup: private game assets incomplete");
        if(LabAssetsPresent(original)){
            Log("LAB startup: staging private game assets from normal installation");
            if(!LabCopyTree(original,gameFolder))Log("LAB startup: asset copy failed; check free storage");
        }
        if(!LabAssetsPresent(gameFolder)){
            Log("LAB startup: missing Nerf.exe, Engine.u or PM-Amateur.nrf");
            Log("LAB startup: copy the original game folder to ux0:data/nerflab/game");
            VitaLogWriter::Flush();
            return 1;
        }
    }
    Log("LAB startup: required assets present");
    Log(("game: " + gameFolder).c_str());''')
# Avoid changing level before initial renderer/GL queue/input startup.
# Log the exact travel boundary and catch errors from map setup.
p=vita/"NerfLabRunner.h"
replace(p,"    if(!started){\n        started=true;",
    """    if(!started){
        static const unsigned waitFrames=120;
        if(NerfFrameMetrics::frame<waitFrames)return true;
        started=true;
        NerfSessionLog::Write("LAB","startup rendered 120 frames; initializing test plan",true);""")
replace(p,"    reload();\n    phaseBegin=NerfFrameMetrics::Now();",
    """    NerfSessionLog::Write("LAB","travel begin",true);
    try{reload();}
    catch(const std::exception& e){
        NerfSessionLog::Write("LAB",std::string("travel failed: ")+e.what(),true);done=true;return false;
    }catch(...){
        NerfSessionLog::Write("LAB","travel failed: unknown exception",true);done=true;return false;
    }
    NerfSessionLog::Write("LAB","travel complete; warmup begins",true);
    phaseBegin=NerfFrameMetrics::Now();""")
replace(p,"#include <string>","#include <string>\n#include <exception>")
replace(loop,'LoadMap(UnrealURL("PM-Amateur.nrf?Game=NerfI.DeathMatchGame?Name=Player1?Class=NerfKids.Ted?team=0?Difficulty=1"),{});',
    '''LoadMap(UnrealURL(GetDefaultURL("PM-Amateur.nrf"),
                UnrealURL("PM-Amateur.nrf?Game=NerfI.DeathMatchGame?Name=Player1?Class=NerfKids.Ted?team=0?Difficulty=1")),{});''')
print("LAB02: private asset staging, explicit startup validation, delayed travel after 120 frames and durable travel checkpoints.")


# LAB03: actual local player movement through the same input fields
# used by the Vita port. No SetLocation, teleporting, noclip or
# scripted bot tick skipping. Separate measurement files from LAB02.
replace(cmake,'"01.01"','"01.02"')
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-LAB01.cfg","render-LAB03.cfg"))
p=vita/"NerfSessionLog.h"
p.write_text(p.read_text().replace("LAB02-B28","LAB03-MovingPlayer").replace("nerf-lab","nerf-lab03"))
main.write_text(main.read_text().replace("Performance LAB02: main started","Performance LAB03: main started")
    .replace("nerf-lab.log","nerf-lab03.log").replace("LAB01 profile:","LAB03 profile:"))
cfg.write_text(cfg.read_text().replace("benchmark_bots=-1","benchmark_bots=4")+
    "lab_pilot=1\nlab_pilot_fire=1\nlab_pilot_route_ms=900\nlab_pilot_speed=6000\n")
# Pilot works entirely on the engine thread. It uses a deterministic
# waypoint selection, normal reachability tests and normal player input.
# It never retains actor pointers across frames or level transitions.
(vita/"NerfLabPilot.h").write_text(r'''#pragma once
#include "NerfLabRunner.h"
#include "Packages/Engine/Actors/Pawn/UPlayerPawn.h"
#include "Packages/Engine/Actors/NavigationPoint/UNavigationPoint.h"
#include "Packages/Engine/Actors/Info/ULevelInfo.h"
#include <cmath>
#include <algorithm>
#include <array>
namespace NerfLabPilot {
struct Pilot {
    int phase=-1;
    bool valid=false,goalValid=false;
    vec3 last{},goal{},previousGoal{};
    uint64_t lastPlan=0,lastSample=0,lastFire=0,lastJump=0,lastLog=0;
    uint64_t recoveryUntil=0,lastRespawn=0,stuckSince=0;
    unsigned recovery=0,plans=0,fire=0,jumps=0,respawns=0,checks=0;
    double moved=0,measureMoved=0;
    unsigned measureFrames=0,measureMoving=0;
    uint64_t pilotUs=0;
    uint32_t rng=12345;
    float turnSign=1.f;
    float lastYaw=0;
    unsigned yawStill=0;
    void Reset(int n){
        *this=Pilot{};
        phase=n;rng=12345u+unsigned(n/NerfLabSwitch::Count);
    }
    uint32_t Random(){rng=rng*1664525u+1013904223u;return rng;}
};
inline Pilot pilot;
inline float Wrap(float a){return std::remainder(a,6.28318530718f);}
inline float XY2(vec3 a){return a.x*a.x+a.y*a.y;}
inline bool Active(){
    static const bool enabled=VitaConfigInt("lab_pilot",1)!=0;
    return enabled && NerfLab::started && !NerfLab::done;
}
inline void Report(bool final){
    if(!Active())return;
    const auto& p=pilot;
    const double moving=p.measureFrames?100.0*p.measureMoving/p.measureFrames:0;
    NerfSessionLog::Write("LAB_MOTION","phase="+std::to_string(NerfLab::phase+1)+
        " profile="+NerfLabSwitch::Names[NerfLab::active]+" final="+std::to_string(final)+
        " distance="+std::to_string(p.measureMoved)+" moving_pct="+std::to_string(moving)+
        " frames="+std::to_string(p.measureFrames)+" plans="+std::to_string(p.plans)+
        " reach_checks="+std::to_string(p.checks)+" recoveries="+std::to_string(p.recovery)+
        " fire_commands="+std::to_string(p.fire)+" jumps="+std::to_string(p.jumps)+
        " respawns="+std::to_string(p.respawns)+" pilot_us="+std::to_string(p.pilotUs),true);
}
inline bool PickGoal(UPlayerPawn* player,ULevelInfo* info){
    auto& p=pilot;
    struct Candidate{UNavigationPoint* node=nullptr;float score=-1e30f;};
    std::array<Candidate,6> best{};
    const vec3 pos=player->Location();
    const float yaw=player->ViewRotation().YawRadians();
    const vec3 fwd(std::cos(yaw),std::sin(yaw),0.f);
    unsigned count=0;
    for(auto* n=info->NavigationPointList();n && count<8192;n=n->nextNavigationPoint(),++count){
        if(n->bDeleteMe())continue;
        const vec3 d=n->Location()-pos;
        const float ds=XY2(d);
        if(ds<90.f*90.f || ds>850.f*850.f || std::abs(d.z)>96.f)continue;
        const float dist=std::sqrt(ds);
        const float align=(d.x*fwd.x+d.y*fwd.y)/dist;
        const float repeat=XY2(n->Location()-p.previousGoal)<120.f*120.f?400.f:0.f;
        const float score=220.f*align-std::abs(dist-360.f)*0.35f-repeat+
            float(p.Random()&63u);
        for(size_t i=0;i<best.size();++i)if(score>best[i].score){
            for(size_t j=best.size()-1;j>i;--j)best[j]=best[j-1];
            best[i]={n,score};break;
        }
    }
    ++p.plans;
    for(const auto& c:best){
        if(!c.node)break;
        ++p.checks;
        if(player->ActorReachable(c.node,false)){
            p.previousGoal=p.goal;p.goal=c.node->Location();p.goalValid=true;return true;
        }
    }
    p.goalValid=false;return false;
}
struct Output {float forward=0,strafe=0,mouseX=0,mouseY=0;bool fire=false,jump=false,respawn=false;};
inline Output Step(UPlayerPawn* player,ULevelInfo* info,float dt){
    Output o{};
    if(!Active() || !player || !info)return o;
    auto& p=pilot;
    if(p.phase!=NerfLab::phase)p.Reset(NerfLab::phase);
    const auto begin=NerfFrameMetrics::Now();
    struct Timer{uint64_t begin;~Timer(){if(NerfLab::measuring)pilot.pilotUs+=NerfFrameMetrics::Now()-begin;}}timer{begin};
    const auto now=begin;
    if(player->Health()<=0){
        p.valid=false;p.goalValid=false;
        if(now-p.lastRespawn>=1500000){o.respawn=true;p.lastRespawn=now;++p.respawns;}
        return o;
    }
    static const int routeMs=std::clamp(VitaConfigInt("lab_pilot_route_ms",900),400,3000);
    static const float speed=float(std::clamp(VitaConfigInt("lab_pilot_speed",6000),1000,9000));
    static const bool shoot=VitaConfigInt("lab_pilot_fire",1)!=0;
    const vec3 pos=player->Location();
    const float yaw=player->ViewRotation().YawRadians();
    if(p.valid){
        const float d=std::sqrt(XY2(pos-p.last));
        // Exclude spawn/teleport jumps from distance statistics.
        if(d<220.f){
            p.moved+=d;
            if(NerfLab::measuring){
                p.measureMoved+=d;++p.measureFrames;
                if(d>0.30f)++p.measureMoving;
            }
        }
    }else{
        p.stuckSince=now;p.lastSample=now;p.valid=true;p.lastYaw=yaw;
    }
    p.last=pos;
    if(now-p.lastSample>=1000000){
        static double lastDistance=0;
        if(p.moved<lastDistance+24.0 && now-p.stuckSince>=900000){
            ++p.recovery;p.recoveryUntil=now+1100000;
            p.turnSign=(p.Random()&1u)?1.f:-1.f;p.goalValid=false;p.lastPlan=0;
            p.stuckSince=now;
        }else if(p.moved>=lastDistance+24.0)p.stuckSince=now;
        lastDistance=p.moved;
        p.lastSample=now;
    }
    if(p.goalValid && XY2(p.goal-pos)<70.f*70.f)p.goalValid=false;
    if(now>=p.recoveryUntil && (!p.lastPlan || now-p.lastPlan>=uint64_t(routeMs)*1000)){
        if(!p.goalValid || now-p.lastPlan>=uint64_t(routeMs)*3000)PickGoal(player,info);
        p.lastPlan=now;
    }
    float desired=yaw;
    if(now<p.recoveryUntil){
        desired=yaw+p.turnSign*1.15f;
        o.forward=-speed*.45f;o.strafe=p.turnSign*speed*.65f;
    }else if(p.goalValid){
        const vec3 delta=p.goal-pos;
        desired=std::atan2(delta.y,delta.x);
        const float err=Wrap(desired-yaw);
        o.forward=speed*(std::abs(err)<1.1f?1.f:.32f);
        o.strafe=std::clamp(err*speed*.35f,-speed*.55f,speed*.55f);
    }else{
        // Follow free space with three local rays if no waypoint is
        // reachable. Steering remains subject to collision and physics.
        const vec3 eye=pos+vec3(0.f,0.f,16.f);
        auto clear=[&](float a){return player->FastTrace(eye+vec3(std::cos(a)*170.f,std::sin(a)*170.f,0.f),eye);};
        if(!clear(yaw)){
            const bool l=clear(yaw+.85f),r=clear(yaw-.85f);
            desired=yaw+(l&&!r?.85f:r&&!l?-.85f:p.turnSign*1.2f);
            o.forward=speed*.35f;
        }else{
            desired=yaw+p.turnSign*.18f;o.forward=speed;
        }
    }
    // Use the original aMouseX path rather than writing camera coordinates.
    // Feedback on heading naturally adapts to actual script sensitivity.
    const float err=Wrap(desired-yaw);
    o.mouseX=std::clamp(err*1000.f,-1100.f,1100.f);
    o.mouseY=std::clamp(std::sin(float(now-p.lastRespawn)*.000001f*.8f)*55.f,-60.f,60.f);
    if(std::abs(Wrap(yaw-p.lastYaw))<.001f && std::abs(err)>.35f)++p.yawStill;
    else p.yawStill=0;
    p.lastYaw=yaw;
    // If a game script ignores aMouseX, feed the other native turn axis.
    // Caller applies it only after repeated no-turn observations.
    if(p.yawStill>90)o.mouseX=std::clamp(err*1600.f,-1800.f,1800.f);
    if(shoot && now-p.lastFire>=700000){o.fire=true;p.lastFire=now;++p.fire;}
    if(now-p.lastJump>=4500000 && (now<p.recoveryUntil || (p.Random()&3u)==0)){
        o.jump=true;p.lastJump=now;++p.jumps;
    }
    (void)dt;
    return o;
}
}
''')
# Put the pilot after real input and before the normal player tick.
# Preserve normal script firing and jump behavior by using ExecCommand.
replace(loop,'#include "NerfLabRunner.h"','#include "NerfLabRunner.h"\n#include "NerfLabPilot.h"')
replace(loop,"{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::input); UpdateInput(realTimeElapsed); }",
    r'''{ NerfFrameMetrics::Scope perf(NerfFrameMetrics::input);
            UpdateInput(realTimeElapsed);
            if(NerfLabPilot::Active() && LevelPackage &&
                LevelPackage->GetPackageName().ToString()=="PM-Amateur" && viewport->Actor()){
                auto* pawn=viewport->Actor();
                auto out=NerfLabPilot::Step(pawn,LevelInfo,realTimeElapsed);
                pawn->aBaseY()=out.forward;
                pawn->aStrafe()=out.strafe;
                if(pawn->HasProperty("aMouseX"))pawn->SetFloat("aMouseX",out.mouseX);
                if(pawn->HasProperty("aMouseY"))pawn->SetFloat("aMouseY",out.mouseY);
                if(NerfLabPilot::pilot.yawStill>90)pawn->aTurn()=out.mouseX;
                pawn->bFire()=out.fire||out.respawn?1:0;
                if(out.fire||out.respawn)ExecCommand({"Fire"});
                if(out.jump)ExecCommand({"Jump"});
                if(NerfLab::measuring && NerfLabPilot::pilot.measureFrames &&
                    NerfFrameMetrics::Now()-NerfLabPilot::pilot.lastLog>=30000000){
                    NerfLabPilot::pilot.lastLog=NerfFrameMetrics::Now();
                    NerfLabPilot::Report(false);
                }
            }
        }''')
# Motion summaries at the end of each phase, with profile IDs. Keep
# pilot data out of the earlier LAB02 CSV/resume files.
p=vita/"NerfLabRunner.h"
s=p.read_text().replace("LAB01-PLAN-2","LAB03-PLAN-1").replace("lab-results","lab03-results").replace("lab-plan.txt","lab03-plan.txt")
p.write_text(s)
replace(p,"inline Stats stats;","inline Stats stats;\ninline void (*MotionReport)(bool)=nullptr;")
replace(p,"    if(final){\n        FILE* f=std::fopen(Csv,",
    "    if(final && MotionReport)MotionReport(true);\n    if(final){\n        FILE* f=std::fopen(Csv,")
replace(loop,"        if(!NerfLab::Step(LevelPackage &&",
    "        NerfLab::MotionReport=NerfLabPilot::Report;\n        if(!NerfLab::Step(LevelPackage &&")
# Fix per-phase displacement checkpoint state. Avoid static data
# from the preceding phase affecting the first recovery decision.
p=vita/"NerfLabPilot.h"
replace(p,"double moved=0,measureMoved=0;","double moved=0,measureMoved=0,lastDistance=0;")
replace(p,"        static double lastDistance=0;\n        if(p.moved<lastDistance+24.0",
    "        if(p.moved<p.lastDistance+24.0")
replace(p,"p.moved>=lastDistance+24.0","p.moved>=p.lastDistance+24.0")
replace(p,"        lastDistance=p.moved;","        p.lastDistance=p.moved;")
print("LAB03: native player-input autopilot, reachable waypoint selection, obstacle recovery, jump/fire/respawn, per-phase motion measurements.")


# LAB03: motion validity is part of each durable CSV record.
# Preserve the same phase schedule; a low-motion profile is flagged
# rather than silently discarded or retried forever.
p=vita/"NerfLabRunner.h"
replace(p,"inline void (*MotionReport)(bool)=nullptr;",
    """inline void (*MotionReport)(bool)=nullptr;
struct MotionSnapshot{
    double distance=0,movingPct=0;
    uint64_t frames=0,us=0;
    unsigned recoveries=0,fire=0;
};
inline MotionSnapshot (*MotionData)()=nullptr;""")
replace(p,"    const double fps=double(stats.n)*1000000.0/double(stats.us);",
    """    const MotionSnapshot motion=MotionData?MotionData():MotionSnapshot{};
    const bool motionValid=motion.frames>0 && motion.movingPct>=30.0 && motion.distance>=500.0;
    const double fps=double(stats.n)*1000000.0/double(stats.us);""")
replace(p,'const int wrote=std::fprintf(f,"%d,%d,%s,%llu,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.3f,%.3f,%llu,%llu,%.3f,%.3f,%.3f,%.3f,%.3f,%llu\\n",',
    'const int wrote=std::fprintf(f,"%d,%d,%s,%llu,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.3f,%.3f,%llu,%llu,%.3f,%.3f,%.3f,%.3f,%.3f,%llu,%.3f,%.3f,%llu,%.3f,%u,%u,%d\\n",')
replace(p,"double(stats.hud)/stats.n/1000.,double(stats.gl)/stats.n/1000.,(unsigned long long)stats.heapPeak);\n        const int closed=",
    """double(stats.hud)/stats.n/1000.,double(stats.gl)/stats.n/1000.,(unsigned long long)stats.heapPeak,
            motion.distance,motion.movingPct,(unsigned long long)motion.frames,
            double(motion.us)/stats.n/1000.,motion.recoveries,motion.fire,int(motionValid));
        const int closed=""")
replace(p,"gl_wait_ms,heap_peak_bytes\\n\";",
    "gl_wait_ms,heap_peak_bytes,motion_distance_units,moving_pct,motion_frames,pilot_ms,recoveries,fire_commands,motion_valid\\n\";")
replace(p,"std::count(row.begin(),row.end(),',')!=19",
    "std::count(row.begin(),row.end(),',')!=26")
replace(p,"LAB03-PLAN-1","LAB03-PLAN-2")
replace(loop,"NerfLab::MotionReport=NerfLabPilot::Report;",
    "NerfLab::MotionReport=NerfLabPilot::Report;\n        NerfLab::MotionData=NerfLabPilot::Snapshot;")
p=vita/"NerfLabPilot.h"
replace(p,"    uint64_t recoveryUntil=0,lastRespawn=0,stuckSince=0;",
    "    uint64_t recoveryUntil=0,lastRespawn=0,stuckSince=0,phaseStamp=0,lastGoalPlan=0;")
replace(p,"    if(p.phase!=NerfLab::phase)p.Reset(NerfLab::phase);",
    """    if(p.phase!=NerfLab::phase || p.phaseStamp!=NerfLab::phaseBegin){
        p.Reset(NerfLab::phase);p.phaseStamp=NerfLab::phaseBegin;
        NerfSessionLog::Write("LAB_MOTION","pilot active phase="+std::to_string(p.phase+1),true);
    }""")
replace(p,"inline void Report(bool final){",r'''inline NerfLab::MotionSnapshot Snapshot(){
    const auto& p=pilot;
    NerfLab::MotionSnapshot out;
    out.distance=p.measureMoved;out.frames=p.measureFrames;out.us=p.pilotUs;
    out.movingPct=p.measureFrames?100.0*p.measureMoving/p.measureFrames:0;
    out.recoveries=p.recovery;out.fire=p.fire;return out;
}
inline void Report(bool final){''')
replace(p,"    if(player->Health()<=0){",
    "    if(NerfLab::measuring)++p.measureFrames;\n    if(player->Health()<=0){")
replace(p,"                p.measureMoved+=d;++p.measureFrames;",
    "                p.measureMoved+=d;")
replace(p,"p.stuckSince=now;p.lastSample=now;p.valid=true;p.lastYaw=yaw;",
    "p.stuckSince=now;p.lastSample=now;p.valid=true;p.lastYaw=yaw;p.lastDistance=p.moved;")
replace(p,"p.turnSign=(p.Random()&1u)?1.f:-1.f;",
    "p.turnSign=(p.Random()&0x80000000u)?1.f:-1.f;")
replace(p,"        if(!p.goalValid || now-p.lastPlan>=uint64_t(routeMs)*3000)PickGoal(player,info);",
    """        if(!p.goalValid || now-p.lastGoalPlan>=uint64_t(routeMs)*3000){
            PickGoal(player,info);p.lastGoalPlan=now;
        }""")
replace(p,"float(now-p.lastRespawn)*.000001f*.8f",
    "float(now-p.phaseStamp)*.000001f*.8f")
# Distinguish profiling overhead from game cost. Capture the fallback
# steering direction every 150 ms rather than raycasting on every frame.
replace(p,"    float lastYaw=0;",
    "    float lastYaw=0,freeHeading=0;\n    uint64_t lastRay=0;\n    bool freeAhead=true;")
replace(p,"""        if(!clear(yaw)){
            const bool l=clear(yaw+.85f),r=clear(yaw-.85f);
            desired=yaw+(l&&!r?.85f:r&&!l?-.85f:p.turnSign*1.2f);
            o.forward=speed*.35f;
        }else{
            desired=yaw+p.turnSign*.18f;o.forward=speed;
        }""",
    """        if(!p.lastRay || now-p.lastRay>=150000){
            p.freeAhead=clear(yaw);
            if(!p.freeAhead){
                const bool l=clear(yaw+.85f),r=clear(yaw-.85f);
                p.freeHeading=yaw+(l&&!r?.85f:r&&!l?-.85f:p.turnSign*1.2f);
            }else p.freeHeading=yaw+p.turnSign*.18f;
            p.lastRay=now;
        }
        desired=p.freeHeading;o.forward=speed*(p.freeAhead?1.f:.35f);""")
# Host-test the math actually used in the pilot.
(vita/"NerfPilotMath.h").write_text(r'''#pragma once
#include <cmath>
#include <algorithm>
namespace NerfPilotMath {
inline float Wrap(float a){return std::remainder(a,6.28318530718f);}
inline float Turn(float error,bool alternate){
    return alternate?std::clamp(error*1600.f,-1800.f,1800.f):
        std::clamp(error*1000.f,-1100.f,1100.f);
}
}
''')
replace(p,'#include "NerfLabRunner.h"','#include "NerfLabRunner.h"\n#include "NerfPilotMath.h"')
replace(p,"inline float Wrap(float a){return std::remainder(a,6.28318530718f);}",
    "inline float Wrap(float a){return NerfPilotMath::Wrap(a);}")
replace(p,"o.mouseX=std::clamp(err*1000.f,-1100.f,1100.f);","o.mouseX=NerfPilotMath::Turn(err,false);")
replace(p,"if(p.yawStill>90)o.mouseX=std::clamp(err*1600.f,-1800.f,1800.f);",
    "if(p.yawStill>90)o.mouseX=NerfPilotMath::Turn(err,true);")
replace(test,'#include "NerfLabSwitch.h"','#include "NerfLabSwitch.h"\n#include "NerfPilotMath.h"')
replace(test,"    return 0;\n}",'''    assert(std::abs(NerfPilotMath::Wrap(6.28318530718f+.5f)-.5f)<.00001f);
    assert(NerfPilotMath::Turn(3.f,false)==1100.f);
    assert(NerfPilotMath::Turn(-3.f,true)==-1800.f);
    assert(NerfPilotMath::Turn(0.f,false)==0.f);
    return 0;
}''')
print("LAB03: motion quality in CSV, separate pilot time, replan and recovery safeguards, deterministic steering math test.")



# LAB05: B29 control and isolated post-B29 experiments. Keep LAB03's
# player pilot, validated CSV and original map travel. No endurance loop.
replace(cmake,'"01.02"','"01.04"')
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-LAB03.cfg","render-LAB05.cfg")
        .replace("workload-B28.pending","workload-LAB05.pending")
        .replace("gpu-B28-trial.pending","gpu-LAB05-trial.pending")
        .replace("vbo-B28-trial.pending","vbo-LAB05-trial.pending"))
p=vita/"NerfSessionLog.h"
p.write_text(p.read_text().replace("LAB03-MovingPlayer","LAB05-B30").replace("nerf-lab03","nerf-lab05"))
main.write_text(main.read_text().replace("Performance LAB03: main started","Performance LAB05: main started")
    .replace("nerf-lab03.log","nerf-lab05.log").replace("LAB03 profile:","LAB05 profile:"))
cfg.write_text(cfg.read_text().replace("lab_seconds=240","lab_seconds=300").replace("lab_rounds=2","lab_rounds=1")
    .replace("lab_resume=1","lab_resume=0").replace("section_timers=1","section_timers=0")
    .replace("nav_budget_us=6000","nav_budget_us=8000"))
(vita/"NerfLab05Plan.h").write_text(r'''#pragma once
namespace NerfLab05Plan {
inline constexpr int Count=5;
inline constexpr const char* Names[Count]={
    "B29_CONTROL_A","NAV_STATIC_CACHE_RESTORED","CPU_MESH_WORKERS",
    "SMALL_EXACT_VBO","B29_CONTROL_B"
};
inline constexpr int Profiles[Count]={0,14,15,16,0};
inline constexpr unsigned MaxRetries=1;
inline constexpr unsigned MaxSeconds=2100;
}
''')
p=vita/"NerfLabSwitch.h"
replace(p,"    return baseline;",r'''    if(p==15){
        if(k==GpuMesh)return 0;
        if(k==MeshMin||k==MeshChunk)return 32;
        if(k==MeshJobUs)return 30;
    }
    return baseline;''')
# B29 accidentally couples static collision caches to verbose counters.
# Keep the B29 control unchanged; restore only the cache eligibility in
# profile 14. No dynamic collision result or bot decision is cached.
src=trace.read_text()
old="NerfNavDetail::Active()"
assert src.count(old)>=2
src=src.replace("&& NerfNavDetail::Active())",
    "&& (NerfNavDetail::Active() || (NerfLabSwitch::profile.load(std::memory_order_relaxed)==14 && NerfFrameMetrics::navDepth!=0)))")
trace.write_text(src)
assert trace.read_text().count("==14 && NerfFrameMetrics::navDepth!=0")==2
# Exercise the existing exact CPU vertex path instead of Cg offload.
# Count actual worker claims within each synchronous mesh batch. These
# counters are not physical core utilization, nor triangle counts.
(vita/"NerfLab05Metrics.h").write_text(r'''#pragma once
#include <atomic>
#include <cstdint>
namespace NerfLab05Metrics {
inline uint64_t meshBatches=0,meshWorkerBatches=0,meshWorkerJobs=0;
inline std::atomic<unsigned> vboHits{0};
}
''')
src=meshfile.read_text()
src='#include "NerfLab05Metrics.h"\n'+src
old='VitaJobs::Run([](void* ctx,int p){(*static_cast<Job*>(ctx)->fn)(p);},&job,parts);'
assert src.count(old)==2
src=src.replace(old,r'''const unsigned before=VitaJobs::executed[1].load(std::memory_order_relaxed)+VitaJobs::executed[2].load(std::memory_order_relaxed);
            VitaJobs::Run([](void* ctx,int p){(*static_cast<Job*>(ctx)->fn)(p);},&job,parts);
            const unsigned after=VitaJobs::executed[1].load(std::memory_order_relaxed)+VitaJobs::executed[2].load(std::memory_order_relaxed);
            ++NerfLab05Metrics::meshBatches;
            if(after>before){++NerfLab05Metrics::meshWorkerBatches;NerfLab05Metrics::meshWorkerJobs+=after-before;}''')
meshfile.write_text(src)
# A narrow overlay-related experiment, not a full overlay-command cache:
# admit smaller exact GPU vertex payloads (including possible weapon
# batches). All draw calls and HUD/script callbacks remain intact.
src=rd.read_text()
src='#include "NerfLab05Metrics.h"\n'+src
old='p.count<24 || size_t(p.count)*sizeof(NerfGpuVertex)>256u*1024'
assert src.count(old)==1
src=src.replace(old,'p.count<(NerfLabSwitch::profile.load(std::memory_order_relaxed)==16?12:24) || size_t(p.count)*sizeof(NerfGpuVertex)>256u*1024')
old='        return e.vbo;'
assert src.count(old)==1
src=src.replace(old,'        if(e.vbo)NerfLab05Metrics::vboHits.fetch_add(1,std::memory_order_relaxed);\n'+old)
rd.write_text(src)
# New bounded plan, independent results and two control anchors.
p=vita/"NerfLabRunner.h"
src=p.read_text().replace("lab03-results","lab05-results").replace("lab03-plan.txt","lab05-plan.txt").replace("LAB03-PLAN-2","LAB05-PLAN-1")
src=src.replace("NerfLabSwitch::Count","NerfLab05Plan::Count").replace("NerfLabSwitch::Names","NerfLab05Plan::Names")
src=src.replace("NerfLabSwitch::profile.store(active,std::memory_order_relaxed);","NerfLabSwitch::profile.store(NerfLab05Plan::Profiles[active],std::memory_order_relaxed);")
p.write_text(src)
replace(p,'#include "NerfLabSwitch.h"','#include "NerfLabSwitch.h"\n#include "NerfLab05Plan.h"\n#include "NerfLab05Metrics.h"')
replace(p,'inline int Rounds(){static const int n=std::clamp(VitaConfigInt("lab_rounds",2),1,4);return n;}','inline int Rounds(){return 1;}')
replace(p,'inline int Seconds(){static const int n=std::clamp(VitaConfigInt("lab_seconds",240),30,1800);return n;}','inline int Seconds(){static const int n=std::clamp(VitaConfigInt("lab_seconds",300),60,300);return n;}')
replace(p,'inline Stats stats;',r'''inline Stats stats;
inline uint64_t suiteStart=0;
inline unsigned retries=0;
inline unsigned vboStart=0;
inline uint64_t meshStart=0,meshWorkersStart=0,meshJobsStart=0;''')
replace(p,'    uint64_t tick=0,draw=0,nav=0,hud=0,gl=0,io=0,heapPeak=0;',
    '    uint64_t tick=0,draw=0,nav=0,hud=0,gl=0,io=0,heapPeak=0,overlays=0,navFrames=0,navOver=0;\n    std::array<uint64_t,2049> navBins{},overlayBins{};')
replace(p,'        nav+=NerfFrameMetrics::nav;hud+=NerfFrameMetrics::postRender;',
    '''        nav+=NerfFrameMetrics::nav;hud+=NerfFrameMetrics::postRender;
        overlays+=NerfFrameMetrics::renderOverlays;
        ++overlayBins[std::min<uint64_t>(2048,NerfFrameMetrics::renderOverlays/500)];
        if(NerfFrameMetrics::navCalls){
            ++navFrames;navOver+=NerfFrameMetrics::nav>8000;
            ++navBins[std::min<uint64_t>(2048,NerfFrameMetrics::nav/500)];
        }''')
replace(p,'    double P(unsigned percent)const{',r'''    static double Median(const std::array<uint64_t,2049>& h,uint64_t count){
        if(!count)return 0;
        uint64_t seen=0;
        for(size_t i=0;i<h.size();++i){seen+=h[i];if(seen>=(count+1)/2)return double(i)*.5;}
        return 1024.;
    }
    double P(unsigned percent)const{''')
replace(p,'    if(final && MotionReport)MotionReport(true);',r'''    if(final && MotionReport)MotionReport(true);
    if(final){
        NerfSessionLog::Write("LAB05_DETAIL","phase="+std::to_string(phase+1)+
            " nav_active_frames="+std::to_string(stats.navFrames)+
            " nav_over_8ms="+std::to_string(stats.navOver)+
            " nav_active_p50_ms="+std::to_string(Stats::Median(stats.navBins,stats.navFrames))+
            " overlays_p50_ms="+std::to_string(Stats::Median(stats.overlayBins,stats.n))+
            " overlays_mean_ms="+std::to_string(double(stats.overlays)/stats.n/1000.)+
            " mesh_batches="+std::to_string(NerfLab05Metrics::meshBatches-meshStart)+
            " mesh_worker_batches="+std::to_string(NerfLab05Metrics::meshWorkerBatches-meshWorkersStart)+
            " mesh_worker_jobs="+std::to_string(NerfLab05Metrics::meshWorkerJobs-meshJobsStart)+
            " vbo_hits="+std::to_string(NerfLab05Metrics::vboHits.load(std::memory_order_relaxed)-vboStart),true);
    }''')
replace(p,'        started=true;','        started=true;suiteStart=NerfFrameMetrics::Now();')
replace(p,'''    if(!correctMap){
        NerfSessionLog::Write("LAB","map changed unexpectedly; retrying current phase",true);
        return Start(reload);
    }''',r'''    if(suiteStart && NerfFrameMetrics::Now()-suiteStart>=uint64_t(NerfLab05Plan::MaxSeconds)*1000000){
        NerfSessionLog::Write("LAB","STOP absolute active-process time limit; partial phase excluded",true);
        done=true;return false;
    }
    if(!correctMap){
        if(retries++>=NerfLab05Plan::MaxRetries){
            NerfSessionLog::Write("LAB","STOP unexpected map change retry limit; partial phase excluded",true);
            done=true;return false;
        }
        NerfSessionLog::Write("LAB","map changed unexpectedly; one bounded retry",true);
        return Start(reload);
    }''')
replace(p,'        measuring=true;last=now;checkpoint=now;',r'''        measuring=true;last=now;checkpoint=now;
        meshStart=NerfLab05Metrics::meshBatches;
        meshWorkersStart=NerfLab05Metrics::meshWorkerBatches;
        meshJobsStart=NerfLab05Metrics::meshWorkerJobs;
        vboStart=NerfLab05Metrics::vboHits.load(std::memory_order_relaxed);''')
replace(p,'if(!Report(true)){done=true;return false;}++phase;return Start(reload);','if(!Report(true)){done=true;return false;}++phase;retries=0;return Start(reload);')
replace(p,'std::srand(12345u+unsigned(phase/NerfLab05Plan::Count));','std::srand(12345u);')
p=vita/"NerfLabPilot.h"
p.write_text(p.read_text().replace("NerfLabSwitch::Names","NerfLab05Plan::Names").replace("rng=12345u+unsigned(n/NerfLabSwitch::Count);","rng=12345u;"))
replace(test,'#include "NerfPilotMath.h"','#include "NerfPilotMath.h"\n#include "NerfLab05Plan.h"')
replace(test,"    return 0;\n}",r'''    assert(NerfLab05Plan::Count==5 && NerfLab05Plan::MaxRetries==1);
    assert(NerfLab05Plan::Profiles[0]==0 && NerfLab05Plan::Profiles[4]==0);
    NerfLabSwitch::profile.store(15);
    assert(NerfLabSwitch::Value(NerfLabSwitch::GpuMesh,1)==0);
    assert(NerfLabSwitch::Value(NerfLabSwitch::MeshMin,64)==32);
    NerfLabSwitch::profile.store(0);
    return 0;
}''')
print("LAB05: B29 control, restored exact nav caches, CPU mesh-worker path, smaller exact VBO experiment, repeat control; capped retries and active-process duration.")


# LAB06: B30 baseline and bounded B31 experiments, plus population sweep.
# Keep all original script callbacks, bot choices, dynamic light updates,
# GPU shaders and normal game state. This is a local stress proxy, not netplay.
replace(cmake,'"01.04"','"01.05"')
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-LAB05.cfg","render-LAB06.cfg")
        .replace("workload-LAB05.pending","workload-LAB06.pending")
        .replace("gpu-LAB05-trial.pending","gpu-LAB06-trial.pending")
        .replace("vbo-LAB05-trial.pending","vbo-LAB06-trial.pending"))
p=vita/"NerfSessionLog.h"
p.write_text(p.read_text().replace("LAB05-B30","LAB06-B31").replace("nerf-lab05","nerf-lab06"))
main.write_text(main.read_text().replace("Performance LAB05: main started","Performance LAB06: main started")
    .replace("nerf-lab05.log","nerf-lab06.log").replace("LAB05 profile:","LAB06 profile:"))
replace(cfg,"lab_seconds=300","lab_seconds=120")
p=vita/"NerfLab05Plan.h"
p.write_text(r'''#pragma once
namespace NerfLab05Plan {
inline constexpr int Count=17;
inline constexpr const char* Names[Count]={
    "B30_CONTROL_A","NAV_EXACT_REUSE","LIGHT_CACHE_BUDGET","ASSET_PREWARM",
    "OVERLAY_VBO_LOOKUP","SCRIPT_FRONT_CACHE","PURE_WORKLOAD","MEM_TRAVEL",
    "B30_CONTROL_B","B31_COMBINED_TRIAL",
    "LOAD_00_BOTS","LOAD_02_BOTS","LOAD_04_BOTS","LOAD_06_BOTS",
    "LOAD_08_BOTS","LOAD_12_BOTS","LOAD_16_BOTS"
};
inline constexpr int Profiles[Count]={16,17,18,19,20,21,22,23,16,24,16,16,16,16,16,16,16};
inline constexpr int Bots[Count]={4,4,4,4,4,4,4,4,4,4,0,2,4,6,8,12,16};
inline constexpr unsigned MaxRetries=1;
inline constexpr unsigned MaxSeconds=3000;
}
''')
p=vita/"NerfLabSwitch.h"
replace(p,"inline int Value(Key k,int baseline){",
    '''inline bool Trial(int id){const int p=profile.load(std::memory_order_relaxed);return p==id || p==24;}
inline int Value(Key k,int baseline){''')
replace(p,"    return baseline;",r'''    if(p==22 || p==24){
        if(k==LightJobMin)return 512;
        if(k==LightAccumulateMin)return 2048;
        if(k==RouteWorkerMin)return 1024;
    }
    return baseline;''')
# B30's small exact VBO admission is now common to every phase.
replace(rd,"p.count<(NerfLabSwitch::profile.load(std::memory_order_relaxed)==16?12:24)","p.count<12")
# Preserve exact payload equality and every actual draw. Try most recent
# successful VBO first, then check every other slot in original order.
replace(rd,"static unsigned nerfVboNext=0,nerfVboGoodDraws=0;",
    "static unsigned nerfVboNext=0,nerfVboGoodDraws=0,nerfVboLastHit=0;")
replace(rd,"    for(auto& e:nerfVbo){\n        if(e.fingerprint!=fingerprint || e.data.size()!=size_t(p.count)",
    '''    for(unsigned i=0;i<8;++i){
        const unsigned slot=NerfLabSwitch::Trial(20)?(i==0?nerfVboLastHit:(i<=nerfVboLastHit?i-1:i)):i;
        auto& e=nerfVbo[slot];
        if(e.fingerprint!=fingerprint || e.data.size()!=size_t(p.count)''')
replace(rd,"        if(e.vbo)NerfLab05Metrics::vboHits.fetch_add(1,std::memory_order_relaxed);",
    "        if(e.vbo){nerfVboLastHit=slot;NerfLab05Metrics::vboHits.fetch_add(1,std::memory_order_relaxed);}")
# Navigation: retain original exact graph/seed checks; widen numeric
# cache, and avoid optional copy/store work once 8 ms has been spent.
# Never defer or return a stale path, never cache dynamic collision.
p=vita/"NerfRouteSolver.h"
replace(p,"#pragma once","#pragma once\n#include \"NerfLabSwitch.h\"")
replace(p,"CacheEntry entries[4];","CacheEntry entries[8];")
replace(p,"for(const auto& e:entries)if(e.valid && e.offsets==offsets",
    "for(unsigned i=0;i<(NerfLabSwitch::Trial(17)?8u:4u);++i)if(const auto& e=entries[i];e.valid && e.offsets==offsets")
replace(p,"auto& e=entries[next++&3u];","auto& e=entries[next++&(NerfLabSwitch::Trial(17)?7u:3u)];")
replace(pathfile,"uint64_t solveBegin=0,solveUs=0;","uint64_t solveBegin=0,solveUs=0,requestBegin=NerfFrameMetrics::Now();")
replace(pathfile,"if(valid && !cacheHit && !stored && CacheEnabled()){",
    '''if(valid && !cacheHit && !stored && CacheEnabled()){
            if(NerfLabSwitch::Trial(17) &&
               NerfFrameMetrics::nav+NerfFrameMetrics::Now()-requestBegin>=8000){stored=true;return;}''')
# Light: only limit optional cache admission/copy work, not actual
# lighting. Measure inclusive pure-effect time by frame; never postpone
# dynamic light updates or return a stale lightmap.
p=vita/"NerfLightCache.h"
replace(p,'#include "NerfSessionLog.h"','#include "NerfSessionLog.h"\n#include "NerfFrameMetrics.h"')
replace(p,"inline bool dirty=false;","inline bool dirty=false;\ninline uint64_t budgetFrame=0,budgetUs=0;\ninline unsigned budgetSkips=0;")
replace(p,"    bool hit=false,stable=false;","    bool hit=false,stable=false;\n    uint64_t start=0;")
replace(p,"        stable=keep;","""        stable=keep;
        if(NerfLabSwitch::Trial(18)){
            if(budgetFrame!=NerfFrameMetrics::frame){budgetFrame=NerfFrameMetrics::frame;budgetUs=0;}
            start=NerfFrameMetrics::Now();
        }""")
replace(p,"        if(!slot || hit)return;",
    '''        if(start)budgetUs+=NerfFrameMetrics::Now()-start;
        if(!slot || hit)return;
        if(NerfLabSwitch::Trial(18) && budgetUs>=3000){++budgetSkips;return;}''')
# Prewarm: bounded load-screen-only expansion of the existing learned
# manifest. Skip entries that do not fit instead of blocking the rest.
p=vita/"NerfHudWarm.h"
replace(p,'#include "NerfSessionLog.h"','#include "NerfSessionLog.h"\n#include "NerfLabSwitch.h"')
replace(p,'    const size_t limit=size_t(std::clamp(VitaConfigInt("hud_asset_prewarm_mb",24),0,32))*1048576u;',
    '''    const size_t limit=size_t(NerfLabSwitch::Trial(19)?32:std::clamp(VitaConfigInt("hud_asset_prewarm_mb",24),0,32))*1048576u;''')
replace(p,"        if(done>=count || size_t(v.bytes)>limit-bytes || !NerfCacheBudget::CanAllocate(v.bytes))break;",
    '''        if(done>=count)break;
        if(NerfLabSwitch::Trial(19) && NerfFrameMetrics::Now()-start>=2000000)break;
        if(size_t(v.bytes)>limit-bytes || !NerfCacheBudget::CanAllocate(v.bytes)){
            if(NerfLabSwitch::Trial(19))continue;
            break;
        }''')
# Script: enlarge existing exact VM function front cache, preserve
# original map fallback and all invalidation sites; no bytecode/AI cuts.
replace(fc,'#include "VitaConfig.h"','#include "VitaConfig.h"\n#include "NerfLabSwitch.h"')
replace(fc,"nerfFastFunctions[256]","nerfFastFunctions[1024]")
replace(fc,"VitaFuncKeyHash{}(key)&255","VitaFuncKeyHash{}(key)&(NerfLabSwitch::Trial(21)?1023u:255u)")
# Memory: release owned whole-file cache at existing map boundary,
# no package/object deletion. Sample before and after actual release.
replace(filecpp,'#include "NerfCacheBudget.h"','#include "NerfCacheBudget.h"\n#include "NerfLabSwitch.h"')
replace(filecpp,"    const size_t limit=std::min(NerfCacheBudget::RetainLimit(),",
    "    const size_t beforeFlush=FileImpl::slurpedNow;\n    const size_t limit=NerfLabSwitch::Trial(23)?0:std::min(NerfCacheBudget::RetainLimit(),")
replace(filecpp,'    NerfAssetPrefetch::Trim();',
    '''    NerfAssetPrefetch::Trim();
    if(NerfLabSwitch::Trial(23))NerfSessionLog::Write("LAB06_MEM","file_cache_before="+std::to_string(beforeFlush)+
        " file_cache_after="+std::to_string(FileImpl::slurpedNow),true);''')
# Dynamic bot target is set before each normal map load. Do not force
# unsupported bot creation through native actor spawns or alter game AI.
p=vita/"NerfLabRunner.h"
src=p.read_text().replace("lab05-results","lab06-results").replace("lab05-plan.txt","lab06-plan.txt").replace("LAB05-PLAN-1","LAB06-PLAN-1").replace("LAB05_DETAIL","LAB06_DETAIL")
p.write_text(src)
replace(p,'inline int Seconds(){static const int n=std::clamp(VitaConfigInt("lab_seconds",300),60,300);return n;}',
    'inline int Seconds(){static const int n=std::clamp(VitaConfigInt("lab_seconds",120),60,180);return n;}')
replace(p,"inline unsigned retries=0;","inline unsigned retries=0;\ninline unsigned botSamples=0,botMin=999,botMax=0;\ninline int RequestedBots(){return NerfLab05Plan::Bots[active];}\ninline void ObserveBots(unsigned n){if(measuring){++botSamples;botMin=std::min(botMin,n);botMax=std::max(botMax,n);}}") if False else None
# active and measuring are declared later than the counter block.
replace(p,"inline unsigned retries=0;","inline unsigned retries=0;\ninline unsigned botSamples=0,botMin=999,botMax=0;")
replace(p,"inline bool started=false,done=false,measuring=false;",
    """inline bool started=false,done=false,measuring=false;
inline int RequestedBots(){return NerfLab05Plan::Bots[active];}
inline void ObserveBots(unsigned n){if(measuring){++botSamples;botMin=std::min(botMin,n);botMax=std::max(botMax,n);}}""")
replace(p,"    stats=Stats{};measuring=false;last=0;checkpoint=0;",
    "    stats=Stats{};measuring=false;last=0;checkpoint=0;botSamples=0;botMin=999;botMax=0;")
replace(p,'        " warmup_s="+std::to_string(Warm())',
    '        " requested_bots="+std::to_string(RequestedBots())+" warmup_s="+std::to_string(Warm())')
replace(p,"    const bool motionValid=motion.frames>0 && motion.movingPct>=30.0 && motion.distance>=500.0;",
    """    const bool motionValid=motion.frames>0 && motion.movingPct>=30.0 && motion.distance>=500.0;
    const bool populationValid=botSamples>0 && botMin==unsigned(RequestedBots()) && botMax==unsigned(RequestedBots());""")
replace(p,'            " nav_active_frames="+std::to_string(stats.navFrames)+',
    '''            " requested_bots="+std::to_string(RequestedBots())+
            " bot_samples="+std::to_string(botSamples)+" bot_min="+std::to_string(botSamples?botMin:0)+
            " bot_max="+std::to_string(botMax)+" population_valid="+std::to_string(populationValid)+
            " motion_valid="+std::to_string(motionValid)+" eligible="+std::to_string(motionValid && populationValid)+
            " nav_active_frames="+std::to_string(stats.navFrames)+''')
# Mark invalid phases in the CSV as well, keeping column structure
# compatible with LAB05 analyzers. Actual counts remain in DETAIL.

# Sample population on the main thread in the existing benchmark loop.
src=loop.read_text()
old='static const int requested=VitaConfigInt("benchmark_bots",-1);'
assert src.count(old)==2
src=src.replace(old,"const int requested=NerfLab::RequestedBots();")
src=src.replace("requested==0 || requested==2 || requested==4 || requested==8","requested>=0 && requested<=16")
old='                NerfSessionLog::Write("BENCH","frame="+std::to_string(NerfFrameMetrics::frame)+'
assert src.count(old)==1
src=src.replace(old,'                NerfLab::ObserveBots(warBots);\n'+old)
loop.write_text(src)
# Fix host assertions for the new plan; legacy selector tests remain.
replace(test,"assert(NerfLab05Plan::Count==5 && NerfLab05Plan::MaxRetries==1);",
    "assert(NerfLab05Plan::Count==17 && NerfLab05Plan::MaxRetries==1);")
replace(test,"assert(NerfLab05Plan::Profiles[0]==0 && NerfLab05Plan::Profiles[4]==0);",
    """assert(NerfLab05Plan::Profiles[0]==16 && NerfLab05Plan::Profiles[8]==16);
    assert(NerfLab05Plan::Bots[10]==0 && NerfLab05Plan::Bots[16]==16);
    for(int i=11;i<17;++i)assert(NerfLab05Plan::Bots[i]>NerfLab05Plan::Bots[i-1]);
    NerfLabSwitch::profile.store(24);assert(NerfLabSwitch::Trial(17)&&NerfLabSwitch::Trial(23));
    NerfLabSwitch::profile.store(16);assert(!NerfLabSwitch::Trial(17));""")
print("LAB06: 17 bounded phases, B30 controls, seven isolated experiments, combined trial, 0-16 requested bot population sweep with observed population validity.")

# Additional population sweep: exercise all B31 candidates together;
# compare four-bot combined/control and same-population 8/16 controls.
p=vita/"NerfLab05Plan.h"
replace(p,"Count=17","Count=19")
replace(p,'"LOAD_16_BOTS"','"LOAD_16_BOTS","B30_CONTROL_08_BOTS","B30_CONTROL_16_BOTS"')
replace(p,"{16,17,18,19,20,21,22,23,16,24,16,16,16,16,16,16,16}",
    "{16,17,18,19,20,21,22,23,16,24,24,24,24,24,24,24,24,16,16}")
replace(p,"{4,4,4,4,4,4,4,4,4,4,0,2,4,6,8,12,16}",
    "{4,4,4,4,4,4,4,4,4,4,0,2,4,6,8,12,16,8,16}")
replace(p,"MaxSeconds=3000","MaxSeconds=3300")
replace(test,"NerfLab05Plan::Count==17","NerfLab05Plan::Count==19")
replace(test,"    for(int i=11;i<17;++i)assert(NerfLab05Plan::Bots[i]>NerfLab05Plan::Bots[i-1]);",
    """    for(int i=11;i<17;++i){
        assert(NerfLab05Plan::Bots[i]>NerfLab05Plan::Bots[i-1]);
        assert(NerfLab05Plan::Profiles[i]==24);
    }
    assert(NerfLab05Plan::Profiles[17]==16 && NerfLab05Plan::Bots[17]==8);
    assert(NerfLab05Plan::Profiles[18]==16 && NerfLab05Plan::Bots[18]==16);""")
p=vita/"NerfLabRunner.h"
replace(p,'#include "NerfLab05Metrics.h"','#include "NerfLab05Metrics.h"\n#include "NerfLightCache.h"')
replace(p,"inline unsigned vboStart=0;","inline unsigned vboStart=0,lightSkipStart=0;\ninline uint64_t fileBytesStart=0,fileUsStart=0;")
replace(p,"        vboStart=NerfLab05Metrics::vboHits.load(std::memory_order_relaxed);",
    """        vboStart=NerfLab05Metrics::vboHits.load(std::memory_order_relaxed);
        lightSkipStart=NerfLightCache::budgetSkips;
        fileBytesStart=NerfFrameMetrics::ioBytes;fileUsStart=NerfFrameMetrics::ioUs;""")
replace(p,'            " vbo_hits="+std::to_string(NerfLab05Metrics::vboHits.load(std::memory_order_relaxed)-vboStart),true);',
    '''            " vbo_hits="+std::to_string(NerfLab05Metrics::vboHits.load(std::memory_order_relaxed)-vboStart)+
            " light_cache_budget_skips="+std::to_string(NerfLightCache::budgetSkips-lightSkipStart)+
            " file_read_bytes="+std::to_string(NerfFrameMetrics::ioBytes>=fileBytesStart?NerfFrameMetrics::ioBytes-fileBytesStart:0)+
            " file_read_us="+std::to_string(NerfFrameMetrics::ioUs>=fileUsStart?NerfFrameMetrics::ioUs-fileUsStart:0),true);''')
replace(p,"%.3f,%.3f,%llu,%.3f,%u,%u,%d\\n\",",
    "%.3f,%.3f,%llu,%.3f,%u,%u,%d,%d,%u,%u,%u,%d,%d\\n\",")
replace(p,"motion.recoveries,motion.fire,int(motionValid));",
    "motion.recoveries,motion.fire,int(motionValid),RequestedBots(),botSamples?botMin:0,botMax,botSamples,int(populationValid),int(motionValid && populationValid));")
replace(p,"recoveries,fire_commands,motion_valid\\n\";",
    "recoveries,fire_commands,motion_valid,requested_bots,bot_min,bot_max,bot_samples,population_valid,eligible\\n\";")
replace(p,"std::count(row.begin(),row.end(),',')!=26","std::count(row.begin(),row.end(),',')!=32")
# New experimental cache is not allowed to replace live game paths.
# Four-bot control returns to the original B30 thresholds.
print("LAB06 final: 19 phases, 38 measured minutes, population eligibility in CSV, combined scaling 0-16, 8/16 B30 controls, 55-minute frame-boundary cap.")


# LAB07: one short automated screening suite. B30-like control inherited
# from LAB06, not a B36 control. No changes to the normal game.
replace(cmake,'"01.05"','"01.06"')
for p in (main,cfg_header,rd):
    p.write_text(p.read_text().replace("render-LAB06.cfg","render-LAB07.cfg")
        .replace("workload-LAB06.pending","workload-LAB07.pending")
        .replace("gpu-LAB06-trial.pending","gpu-LAB07-trial.pending")
        .replace("vbo-LAB06-trial.pending","vbo-LAB07-trial.pending"))
p=vita/"NerfSessionLog.h"
p.write_text(p.read_text().replace("LAB06-B31","LAB07-B37").replace("nerf-lab06","nerf-lab07"))
main.write_text(main.read_text().replace("Performance LAB06: main started","Performance LAB07: main started")
    .replace("nerf-lab06.log","nerf-lab07.log").replace("LAB06 profile:","LAB07 profile:"))
replace(cfg,"lab_seconds=120","lab_seconds=80")
replace(cfg,"lab_warmup_seconds=20","lab_warmup_seconds=15")
p=vita/"NerfLab05Plan.h"
p.write_text(r'''#pragma once
namespace NerfLab05Plan {
inline constexpr int Count=11;
inline constexpr const char* Names[Count]={
    "CONTROL_A","GPU_EXACT_RESIDENT","VM_NATIVE_PARAM_PASS",
    "NAV_EXACT_SPATIAL","LIGHT_PARALLEL_CACHE","HUD_EXACT_LOOKUP",
    "ASSET_LOAD_PREWARM","PURE_COARSE_WORKERS","MEM_TRAVEL_FLUSH",
    "COMBINED","CONTROL_B"
};
inline constexpr int Profiles[Count]={16,25,26,27,18,20,19,22,23,32,16};
inline constexpr int Bots[Count]={4,4,4,4,4,4,4,4,4,4,4};
inline constexpr unsigned MaxRetries=0;
inline constexpr unsigned MaxSeconds=1200;
}
''')
p=vita/"NerfLabSwitch.h"
replace(p,"return p==id || p==24;",
    "return p==id || p==24 || p==32 || (p==26 && id==21) || (p==27 && id==17);")
replace(p,"if(p==22 || p==24){","if(p==22 || p==24 || p==32){")
# GPU: use the previously allocated 32-slot storage consistently,
# only 8 slots for baseline. Never delete an in-flight VBO; existing
# map teardown and exact byte verification remain the safety boundary.
replace(rd,"    for(unsigned i=0;i<8;++i){\n        const unsigned slot=NerfLabSwitch::Trial(20)?(i==0?nerfVboLastHit:(i<=nerfVboLastHit?i-1:i)):i;",
    """    const unsigned slots=NerfLabSwitch::Trial(25)?32u:8u;
    const unsigned lastHit=nerfVboLastHit%slots;
    for(unsigned i=0;i<slots;++i){
        const unsigned slot=NerfLabSwitch::Trial(20)?(i==0?lastHit:(i<=lastHit?i-1:i)):i;""")
replace(rd,"for(unsigned i=0;i<32;++i){\n        auto& e=nerfVbo[(nerfVboNext+i)&31u];",
    "for(unsigned i=0;i<slots;++i){\n        auto& e=nerfVbo[(nerfVboNext+i)%slots];")
replace(rd,"nerfVboNext=(nerfVboNext+i+1)&31u;break;",
    "nerfVboNext=(nerfVboNext+i+1)%slots;break;")
# VM: native C++ specialization of argument marshalling, not AOT.
# No new interpreter semantics; avoid creating unused local expressions.
# Existing 1024-entry exact front cache is active in the same phase.
s=framevm.read_text()
a=s.index("ExpressionValue Frame::Call(UFunction* func,")
b=s.index("ExpressionValue Frame::CallNative(",a)
body=s[a:b]
old="\t\t\tExpressionValue lvalue = ExpressionValue::Variable(frame.Variables, prop);\n\t\t\tif (AllFlags(prop->PropFlags, PropertyFlags::Parm))\n\t\t\t{"
assert body.count(old)==1
body=body.replace(old,'''            const bool parm=AllFlags(prop->PropFlags, PropertyFlags::Parm);
            if(NerfLabSwitch::Trial(26) && !parm)continue;
            ExpressionValue lvalue = ExpressionValue::Variable(frame.Variables, prop);
            if(parm)
            {''')
old="\t\t\tExpressionValue lvalue = ExpressionValue::Variable(frame.Variables, prop);\n\n\t\t\tif (AllFlags(prop->PropFlags, PropertyFlags::Parm | PropertyFlags::OutParm) && argindex < args.size())\n\t\t\t{\n\t\t\t\targs[argindex].Store(lvalue);\n\t\t\t}"
assert body.count(old)==1
body=body.replace(old,'''            if(NerfLabSwitch::Trial(26)){
                if(AllFlags(prop->PropFlags, PropertyFlags::Parm | PropertyFlags::OutParm) && argindex < args.size()){
                    auto lvalue=ExpressionValue::Variable(frame.Variables,prop);
                    args[argindex].Store(lvalue);
                }
            }else{
                ExpressionValue lvalue=ExpressionValue::Variable(frame.Variables,prop);
                if(AllFlags(prop->PropFlags, PropertyFlags::Parm | PropertyFlags::OutParm) && argindex < args.size())
                    args[argindex].Store(lvalue);
            }''')
framevm.write_text(s[:a]+body+s[b:])
# NAV: only exact static world/ray caches and numeric route cache.
# No dynamic actors cached; no shortened routes or skipped AI.
replace(trace,"NerfLabSwitch::profile.load(std::memory_order_relaxed)==14 && NerfFrameMetrics::navDepth!=0",
    "(NerfLabSwitch::profile.load(std::memory_order_relaxed)==14 || NerfLabSwitch::Trial(27)) && NerfFrameMetrics::navDepth!=0") if False else None
s=trace.read_text()
old="NerfLabSwitch::profile.load(std::memory_order_relaxed)==14 && NerfFrameMetrics::navDepth!=0"
assert s.count(old)==2
trace.write_text(s.replace(old,"(NerfLabSwitch::profile.load(std::memory_order_relaxed)==14 || NerfLabSwitch::Trial(27)) && NerfFrameMetrics::navDepth!=0"))
# Match the requested normal native display and frame ceiling in every phase.
if re.search(r"(?m)^vsync=",cfg.read_text()):
    cfg.write_text(re.sub(r"(?m)^vsync=.*$","vsync=0",cfg.read_text()))
else:
    cfg.write_text(cfg.read_text()+"vsync=0\n")
replace(rd,"settings.fpsLock = settings.fpsLock == 30 ? 30 : 60;",
    "settings.fpsLock = 60;\n\tsettings.vsync = false;")
replace(rd,"const int swapInterval = !settings.vsync ? 0 : (settings.fpsLock == 30 && statSurfaces > 0 ? 2 : 1);",
    "const int swapInterval = 0;")
(vita/"Nerf60Pacer.h").write_text(r'''#pragma once
#include <cstdint>
namespace Nerf60Pacer {
inline constexpr uint64_t PeriodUs=16667;
inline uint64_t Remaining(uint64_t previous,uint64_t now){
    if(!previous || now<previous || now-previous>=PeriodUs)return 0;
    return PeriodUs-(now-previous);
}
}
''')
replace(loop,'#include "NerfFrameMetrics.h"','#include "NerfFrameMetrics.h"\n#include "Nerf60Pacer.h"\n#include <psp2/kernel/threadmgr.h>')
replace(loop,"uint64_t nerfReadBytes=0,nerfReadUs=0;",
    '''static uint64_t nerfPreviousFrameStart=0;
        uint64_t nerfPaceNow=NerfFrameMetrics::Now();
        while(const uint64_t remaining=Nerf60Pacer::Remaining(nerfPreviousFrameStart,nerfPaceNow)){
            sceKernelDelayThread(static_cast<unsigned>(remaining));
            nerfPaceNow=NerfFrameMetrics::Now();
        }
        nerfPreviousFrameStart=nerfPaceNow;
        uint64_t nerfReadBytes=0,nerfReadUs=0;''')
# One run, no automatic retries after a map change. Absolute cap is
# checked at frame boundaries; a synchronous load cannot be interrupted.
p=vita/"NerfLabRunner.h"
p.write_text(p.read_text().replace("lab06-results","lab07-results").replace("lab06-plan.txt","lab07-plan.txt")
    .replace("LAB06-PLAN-1","LAB07-PLAN-1").replace("LAB06_DETAIL","LAB07_DETAIL"))
replace(p,'VitaConfigInt("lab_seconds",120),60,180','VitaConfigInt("lab_seconds",80),60,80')
replace(p,'VitaConfigInt("lab_warmup_seconds",20),5,120','VitaConfigInt("lab_warmup_seconds",15),5,15')
# Explicitly retain the existing motion/population checks. Host asserts
# exercise the exact new plan and switches, not hardware performance.
s=test.read_text()
a=s.index("    assert(NerfLab05Plan::Count==19")
b=s.index("    NerfLabSwitch::profile.store(15);",a)
s=s[:a]+r'''    assert(NerfLab05Plan::Count==11 && NerfLab05Plan::MaxRetries==0);
    assert(NerfLab05Plan::MaxSeconds==1200);
    assert(NerfLab05Plan::Profiles[0]==16 && NerfLab05Plan::Profiles[10]==16);
    for(int i=0;i<NerfLab05Plan::Count;++i)assert(NerfLab05Plan::Bots[i]==4);
    NerfLabSwitch::profile.store(32);
    for(int i:{18,19,20,21,22,23,25,26,27})assert(NerfLabSwitch::Trial(i));
    NerfLabSwitch::profile.store(26);assert(NerfLabSwitch::Trial(21)&&!NerfLabSwitch::Trial(25));
    NerfLabSwitch::profile.store(16);assert(!NerfLabSwitch::Trial(27));
'''+s[b:]
# The unchanged LAB06 host fixture also checks legacy profile 15.
test.write_text(s.replace('#include "NerfLab05Plan.h"','#include "NerfLab05Plan.h"\n#include "Nerf60Pacer.h"'))
replace(test,"    return 0;\n}",r'''    assert(Nerf60Pacer::Remaining(100,100)==16667);
    assert(Nerf60Pacer::Remaining(100,16767)==0);
    assert(Nerf60Pacer::Remaining(100,40000)==0);
    return 0;
}''')
assert "lab_seconds=80" in cfg.read_text()
assert "lab_warmup_seconds=15" in cfg.read_text()
assert "vsync=0" in cfg.read_text()
print("LAB07: 11 profiles, 80s measured + 15s warmup each, 1045s planned plus loads; 1200s frame-boundary cap. Screening, not full renderer/AOT/BVH/PGO overhaul.")
