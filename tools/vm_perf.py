"""Cache immutable UnrealScript call metadata after the Cortex-A9 adapter."""
from pathlib import Path
import shutil
import sys
from textwrap import indent

from cortex_a9 import once


def optimize_calls(src):
    # Reuse exactly the same event-name classification for native calls.
    # The instance's probes, current state and DisabledEvents stay live.
    event = src.index("\tif (func->VitaEvent == -2)")
    end = src.index("#else", event)
    helper = """static bool NerfVmEventEnabled(UFunction* func, UObject* instance)
{
	if (func->VitaEvent == -2)
	{
		EventName event = {};
		func->VitaEvent = NameStringToEventName(func->Name, event) ? (int16_t)event : (int16_t)-1;
	}
	if (func->VitaEvent >= 0)
		return instance->IsEventEnabled((EventName)func->VitaEvent);
	return instance->DisabledEvents.empty() || instance->IsEventEnabled(func->Name);
}
"""
    src = once(src, src[event:end],
               "\tif (!NerfVmEventEnabled(func, instance))\n"
               "\t\treturn ExpressionValue::NothingValue();\n")
    anchor = "static bool VitaFastNatives()"
    src = once(src, anchor, helper + anchor)
    # The existing VitaFastOp classification happens on the first call,
    # before VitaFastEval can select its direct operator path.
    src = once(src, "\tif (func->VitaFastOp < 0)\n",
               "\tif (func->VitaFastOp < 0)\n\t{\n"
               '\t\tstatic const bool cacheDispatch = VitaConfigInt("vm_dispatch_cache", 1) != 0;\n'
               "\t\tif (cacheDispatch) func->NerfDispatch = NerfVmDispatch::Inspect(func->Properties);\n")
    src = once(src, "\tif (func->VitaFastOp == 2 && !instance->IsEventEnabled(func->Name))",
               "\t}\n\tif (func->VitaFastOp == 2 && !(func->NerfDispatch.Ready() ?\n"
               "\t\tNerfVmEventEnabled(func, instance) : instance->IsEventEnabled(func->Name)))")

    # Keep B38 parameter initialization, defaults and copying logic. For a
    # validated prefix, avoid scanning locals and skip input-only copy-out.
    start = src.index("\t\t// Store args in function frame local variables")
    end = src.index("\nExpressionValue Frame::CallNative(", start)
    body = src[start:end]
    loop = "\t\tfor (UProperty* prop : func->Properties)\n\t\t{\n"
    setup = """\t\tconst auto& dispatch = func->NerfDispatch;
\t\tconst size_t paramEnd = fastParams && dispatch.Ready() ? size_t(dispatch.count) : func->Properties.size();
"""
    indexed = """\t\tfor (size_t i = argindex; i < paramEnd; ++i)
\t\t{
\t\t\tUProperty* prop = func->Properties[i];
"""
    body = once(body, loop + "#ifdef __vita__ // vita-callargs:",
                setup + indexed + "#ifdef __vita__ // vita-callargs:")
    body = once(body, "\t\targindex = 0;\n" + loop,
                "\t\targindex = fastParams ? dispatch.firstCopy : 0;\n" + indexed)
    return src[:start] + body + src[end:]


def optimize_operators(src):
    # Each function-local static uses a thread-safe initialization guard.
    # Fold the same immutable fast-evaluator options behind one hot guard.
    src = once(src,
        "\tif (statement->VitaFastStmt != 1 || vitaFastOff || !VitaFastEvalMode() || VitaFastEvalCheck() || VitaFastStats())",
        "\tif (statement->VitaFastStmt != 1 || vitaFastOff) return false;\n"
        "\tstatic const bool direct = VitaFastEvalMode() && !VitaFastEvalCheck() && !VitaFastStats();\n"
        "\tif (!direct)")
    # Preserve the original two scans when disabled or the layout was rejected.
    start = src.index("\t\t\t\tint parms = 0, ret = -1;")
    end = src.index("\t\t\t\tconst int inputs =", start)
    scan = src[start:end]
    loop = scan[scan.index("\t\t\t\tfor (UProperty*"):]
    new = """\t\t\t\tconst auto& dispatch = func->NerfDispatch;
\t\t\t\tint parms = 0, ret = -1;
\t\t\t\tbool usual = true;
\t\t\t\tif (dispatch.Ready())
\t\t\t\t{
\t\t\t\t\tparms = dispatch.count;
\t\t\t\t\tret = dispatch.result;
\t\t\t\t}
\t\t\t\telse
\t\t\t\t{
""" + indent(loop, "\t") + "\t\t\t\t}\n"
    src = once(src, scan, new)
    start = src.index("\t\t\t\t\tint index = 0;", start)
    end = src.index("\t\t\t\t\tFrame::StepExpression = e;", start)
    fallback = src[start:end]
    return once(src, fallback, """\t\t\t\t\tif (dispatch.Ready())
\t\t\t\t\t\tdispatch.FinishOperator(frameArgs, made, func->Properties);
\t\t\t\t\telse
\t\t\t\t\t{
""" + indent(fallback, "\t") + "\t\t\t\t\t}\n")


def optimize_actors(level):
    header = level / "ULevel.h"
    src = once(header.read_text(), '#include "ULevelBase.h"',
               '#include "ULevelBase.h"\n#include "Packages/Core/NerfVmDispatch.h"')
    header.write_text(once(src, "\tbool ticked = false;",
                           "\tNerfActorSlots nerfActorSlots;\n\tbool ticked = false;"))
    impl = level / "ULevel.cpp"
    src = impl.read_text()
    # Intern class names once, avoiding per-actor string construction and hashing.
    anchor = "\t\tconst float farDistance = VitaTickFarDistance();"
    src = once(src, anchor, anchor + """
\t\tconst bool tickStatic = VitaTickStatic();
\t\tstatic const NameString lightName("Light"), pathName("PathNode");""")
    src = once(src, "!VitaTickStatic() && actor->bStatic()", "!tickStatic && actor->bStatic()")
    src = once(src, 'UObject::GetUClassName(actor) == "Light" || UObject::GetUClassName(actor) == "PathNode"',
               'UObject::GetUClassName(actor) == lightName || UObject::GetUClassName(actor) == pathName')
    # AllActors reads live slots and scans appended tails on demand. Its
    # global version must change after any compaction, including EntryLevel.
    start = src.index("\tstatic ULevel* indexedLevel = nullptr;")
    end = src.index("#else", start)
    fallback = src[start:end]
    src = once(src, fallback, """\tstatic const bool compact = VitaConfigInt("actor_compact", 1) != 0;
\tif (compact)
\t{
\t\tif (nerfActorSlots.Compact(Actors)) ++vitaActorsVersion;
\t}
\telse
\t{
""" + indent(fallback, "\t") + "\t}\n")
    impl.write_text(src)


def apply(root):
    engine = root / "src/engine/SurrealEngine"
    core = engine / "Packages/Core"
    vita = root / "vita"
    shutil.copyfile(Path(__file__).with_name("vm_dispatch.h"), core / "NerfVmDispatch.h")
    function = core / "UFunction.h"
    src = once(function.read_text(), '#include "UStruct.h"',
               '#include "UStruct.h"\n#include "NerfVmDispatch.h"')
    function.write_text(once(src, "\tint ParmsSize = 0;",
                             "\tNerfVmDispatch NerfDispatch;\n\tint ParmsSize = 0;"))
    frame = engine / "VM/Frame.cpp"
    frame.write_text(optimize_calls(frame.read_text()))
    evaluator = vita / "VitaFastEval.inc"
    evaluator.write_text(optimize_operators(evaluator.read_text()))
    optimize_actors(engine / "Packages/Engine/Resources/Level")
    with (vita / "render.cfg").open("a") as out:
        out.write("vm_dispatch_cache=1\nactor_compact=1\n")
    print("VM: cached native operator layouts, script argument bounds and native event classification.")


if __name__ == "__main__":
    apply(Path(sys.argv[1]).resolve())
