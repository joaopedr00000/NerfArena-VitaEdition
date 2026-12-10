"""Prepare Nerf B11 from pinned Flipendo and SurrealEngine revisions."""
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
    ('"Harry Potter Flipendo"', '"Nerf Arena Blast B11"'),
    ('"FLPD00001"', '"NERF00001"'),
    ('"00.03"', '"00.11"'),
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
replace(main, 'std::remove(VITA_DATA_ROOT "/vita-main.log");', 'std::remove(VITA_DATA_ROOT "/vita-main-prev.log");\n\tstd::rename(VITA_DATA_ROOT "/vita-main.log", VITA_DATA_ROOT "/vita-main-prev.log");\n\tstd::remove(VITA_DATA_ROOT "/nerf-prev.log");\n\tstd::rename(VITA_DATA_ROOT "/nerf.log", VITA_DATA_ROOT "/nerf-prev.log");')
replace(main, 'if (!FolderExists(gameFolder + "/" VITA_GAME_EXE))\n\t\tLog', 'if (!FolderExists(gameFolder + "/" VITA_GAME_EXE) && !FolderExists(gameFolder + "/System/nerf.exe"))\n\t\tLog')
s = main.read_text()
s = re.sub(r"#ifndef VITA_HP2\n\t// The save slot page.*?\n#endif", "", s, count=1, flags=re.S)
s = s.replace('"SE-HP.ini"', '"SE-Nerf.ini"').replace('flipendo: main started', 'nerfvita B11: main started').replace('flipendo: the engine stopped', 'nerfvita: the engine stopped')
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
    "anim_threads=0\nparallel_vis=0\nentry_tick_rate=1\n"
    "gl_thread=0\nsurface_cache=1\nsurface_chunks=2\nsurface_batching=1\n"
    "atlas_direct=1\natlas_pages=2\ntexture_budget_mb=24\n"
    "mesh_fast=1\ntrace_cache=1\nmover_trace=1\nbspinfo_cache=1\n"
    "lightmap_skip=1\nlightmap_incremental=1\ndynamic_light_list=1\n"
    "section_timers=0\nprobes=0\ndisplay_buffers=2\nclipper_scale=25\n"
    "aim_assist=15\nclassic_mesh_cache=1\nclassic_mesh_parallel_min=384\n"
)
(vita / "render.cfg").write_text(config)
# B11 uses a version-specific config, installed BEFORE any reader runs.
# Old render.cfg and every save remain untouched.
replace(main, "\tInstallBundledFiles();",
    '\tconst std::string current = std::string(Root) + "/render-B11.cfg";\n'
    '\tif (!FolderExists(current)) {\n'
    '\t\tconst std::string tmp = current + ".new";\n'
    '\t\tif (!CopyFile("app0:data/render.cfg", tmp) || sceIoRename(tmp.c_str(), current.c_str()) < 0) {\n'
    '\t\t\tstd::remove(tmp.c_str());\n'
    '\t\t\tLog("B11 ERROR: could not install versioned render profile");\n'
    '\t\t\treturn 1;\n'
    '\t\t}\n'
    '\t}\n'
    '\tLog("B11 profile: ux0:data/nerfvita/render-B11.cfg");\n'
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
    replace(config_reader, 'VITA_DATA_ROOT "/render.cfg"', 'VITA_DATA_ROOT "/render-B11.cfg"')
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

# B11: unique visible identity and independently named logs. Never mistake
# logs from B03/B08 for this test. Record a run timestamp as early as possible.
for path in (main, loop, inp):
    s = path.read_text()
    for name in ("vita-main", "nerf", "frame-trace", "input"):
        s = s.replace("/" + name + "-prev.log", "/" + name + "-B11-prev.log")
        s = s.replace("/" + name + ".log", "/" + name + "-B11.log")
    path.write_text(s)
replace(main, '#include <cstdio>', '#include <cstdio>\n#include <ctime>')
replace(main, '\tLog(("clocks: CPU ',
    '\tLog(("session: unix=" + std::to_string((long long)std::time(nullptr)) + " monotonic_us=" + std::to_string((unsigned long long)sceKernelGetSystemTimeWide())).c_str());\n\tLog(("clocks: CPU ')
print("B11: versioned logs and render profile installed.")

# B11: cache immutable internal config after installation, before worker threads.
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
        if (FILE* file = fopen(VITA_DATA_ROOT "/render-B11.cfg", "r"))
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
    Log(("B11 AA: requested MSAA enum=" + std::to_string((int)requested) +
        "; forcing SCE_GXM_MULTISAMPLE_NONE; FXAA absent").c_str());
    return __real_vglInitExtended(pool, width, height, ram, SCE_GXM_MULTISAMPLE_NONE);
}

int main(int, char**)
{""")

# Cleanup only explicitly owned log names, never recurse into game/save data.
# Keep B09's most recent logs for comparisons and B11's current + previous.
replace(main, '\tLog("B11 profile: ux0:data/nerfvita/render-B11.cfg");',
    """    int cleaned = 0;
    for (const char* stem : {"vita-main", "nerf", "frame-trace", "input"})
    {
        const std::string base = std::string(Root) + "/" + stem;
        for (const char* tail : {".log", "-prev.log", "-B09-prev.log", "-B10-prev.log"})
            if (std::remove((base + tail).c_str()) == 0) ++cleaned;
        for (int build = 1; build <= 9; ++build)
        {
            const std::string older = base + "-B0" + std::to_string(build);
            for (const char* tail : {".log", "-prev.log"})
                if (std::remove((older + tail).c_str()) == 0) ++cleaned;
        }
    }
    Log(("B11 log cleaner: removed " + std::to_string(cleaned) + " old diagnostic files").c_str());
\tLog("B11 profile: ux0:data/nerfvita/render-B11.cfg");""")
print("B11: no AA, bounded cache experiment, cached settings and automatic log retention.")

# B11: the original Nerf PDA, rather than the separate legacy HUD menu.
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
# B11 classical mesh optimization: reuse transformed positions and normals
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
    if (count >= size_t(std::max(384, parallelMin)) && VitaJobs::Mode() >= 2 && !VitaJobs::asyncActive)
    {
        auto part = [&](int p) {
            const size_t begin = count * p / 3, end = count * (p + 1) / 3;
            for (size_t n = begin; n < end; ++n) buildVertex(n, cache[n]);
        };
        struct Job { decltype(part)* fn; } job{ &part };
        VitaJobs::Run([](void* ctx, int p) { (*static_cast<Job*>(ctx)->fn)(p); }, &job, 3);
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
print("B11: original PDA entry, native click dispatch, classic vertex cache and parallel transform experiment.")
