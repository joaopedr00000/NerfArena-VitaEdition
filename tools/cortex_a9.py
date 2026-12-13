"""B38 targeted native optimization pass, applied after the pinned B36 adapter."""
from pathlib import Path
import sys


def once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"B38: expected one anchor: {old[:100]}")
    return text.replace(old, new, 1)


def edit(path, old, new):
    path.write_text(once(path.read_text(), old, new))


def optimize_vm(text):
    start = text.index("ExpressionValue Frame::Call(UFunction* func,")
    end = text.index("ExpressionValue Frame::CallNative(", start)
    body = text[start:end]
    # Do not change argument indices, defaults, result load or ReturnParm.
    # Only avoid constructing an unused lvalue for non-parameter properties.
    old = "\t\tint argindex = 0;\n"
    body = once(body, old, old +
        '\t\tstatic const bool fastParams = VitaConfigInt("vm_param_fast", 1) != 0;\n')
    old = "\t\t\tExpressionValue lvalue = ExpressionValue::Variable(frame.Variables, prop);\n\t\t\tif (AllFlags(prop->PropFlags, PropertyFlags::Parm))\n\t\t\t{"
    body = once(body, old,
        "\t\t\tconst bool isParam = AllFlags(prop->PropFlags, PropertyFlags::Parm);\n"
        "\t\t\tif (fastParams && !isParam) continue;\n"
        "\t\t\tExpressionValue lvalue = ExpressionValue::Variable(frame.Variables, prop);\n"
        "\t\t\tif (isParam)\n\t\t\t{")
    old = "\t\t\tExpressionValue lvalue = ExpressionValue::Variable(frame.Variables, prop);\n\n\t\t\tif (AllFlags(prop->PropFlags, PropertyFlags::Parm | PropertyFlags::OutParm) && argindex < args.size())\n\t\t\t{\n\t\t\t\targs[argindex].Store(lvalue);\n\t\t\t}"
    body = once(body, old,
        "\t\t\tconst bool copyOut = AllFlags(prop->PropFlags, PropertyFlags::Parm | PropertyFlags::OutParm) && argindex < args.size();\n"
        "\t\t\tif (!fastParams || copyOut)\n\t\t\t{\n"
        "\t\t\t\tExpressionValue lvalue = ExpressionValue::Variable(frame.Variables, prop);\n"
        "\t\t\t\tif (copyOut) args[argindex].Store(lvalue);\n\t\t\t}")
    return text[:start] + body + text[end:]


def apply(root):
    vita = root / "vita"
    vm = root / "src/engine/SurrealEngine/VM/Frame.cpp"
    cmake = vita / "flipendo-vita.cmake"
    # Core already uses -O3 -marm -mtune=cortex-a9. Tune the other targets
    # without altering the VitaSDK ABI, float semantics or thread safety.
    for target, flags in (
        ("SurrealVideoVita", "-O2 -w"),
        ("SurrealWidgetsVita", "${SDL2_CFLAGS} -O2 -Wno-narrowing"),
        ("flipendo", "-O2 -Wno-narrowing"),
    ):
        edit(cmake, f"target_compile_options({target} PRIVATE {flags})",
             f"target_compile_options({target} PRIVATE {flags} -mtune=cortex-a9)")
    # Upstream LTO link options unconditionally disable safe statics.
    # Remove ONLY that link-time override; keep VITA_NO_SAFE_STATICS=OFF.
    edit(cmake, "-flto=auto -O3 -marm -mtune=cortex-a9 -fno-math-errno -fno-threadsafe-statics)",
         "-flto=auto -O3 -marm -mtune=cortex-a9 -fno-math-errno)")
    vm.write_text(optimize_vm(vm.read_text()))
    cfg = vita / "render.cfg"
    edit(cfg, "mem_travel_flush=0", "mem_travel_flush=1")
    with cfg.open("a") as out:
        out.write("vm_param_fast=1\n")
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp"):
        path = vita / name
        path.write_text(path.read_text().replace("render-B36.cfg", "render-B38.cfg"))
    main = vita / "vita_main.cpp"
    edit(main, "nerfvita B36: main started", "nerfvita B38: main started")
    edit(main, "B36 profile: ux0:data/nerfvita/render-B38.cfg",
         "B38 profile: ux0:data/nerfvita/render-B38.cfg")
    main.write_text(main.read_text().replace("nerf-B36", "nerf-B38"))
    log = vita / "NerfSessionLog.h"
    log.write_text(log.read_text().replace("B36-EndpointBatch", "B38-CortexA9").replace("nerf-B36", "nerf-B38"))
    edit(vita / "CMakeLists.txt", '"00.36"', '"00.38"')
    assert "fps_lock=60" in cfg.read_text() and "vsync=0" in cfg.read_text()
    print("B38: VM parameter fast path, memory travel flush, Cortex-A9 target tuning; LTO selected at configure time.")


if __name__ == "__main__":
    apply(Path(sys.argv[1]).resolve())
