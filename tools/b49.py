"""Remove obsolete versioned files on boot and reduce repeated CPU work."""
from pathlib import Path
import sys
from cortex_a9 import once, edit


def main(root):
    v = root / "vita"
    e = root / "src/engine/SurrealEngine"
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B48" not in s:
            raise RuntimeError(name)
        p.write_text(s.replace("B48-Mesh", "B49-CPU").replace("B48", "B49"))
    edit(v / "CMakeLists.txt", '"00.48"', '"00.49"')
    with (v / "render.cfg").open("a") as f:
        f.write("\ncleanup_old_versions=1\ntick_sample_every=120\n")

    # Run after profile installation. Never mutate the directory during enumeration.
    marker = 'Log("B49 profile: ux0:data/nerfvita/render-B49.cfg");'
    edit(v / "vita_main.cpp", marker, marker + """
    if (VitaConfigInt("cleanup_old_versions",1)) {
        std::vector<std::string> old;
        const SceUID dir=sceIoDopen(Root);
        int status=dir;
        if (dir>=0) {
            SceIoDirent item{};
            while ((status=sceIoDread(dir,&item))>0) {
                if (SCE_S_ISREG(item.d_stat.st_mode) && NerfObsolete(item.d_name,49))
                    old.emplace_back(item.d_name);
                item=SceIoDirent{};
            }
            if (sceIoDclose(dir)<0) status=-1;
        }
        unsigned removed=0, failed=0;
        unsigned long long bytes=0;
        if (status==0) for (const auto& name:old) {
            auto path=std::string(Root)+"/"+name;
            SceIoStat st{};
            if (sceIoGetstat(path.c_str(),&st)>=0 && SCE_S_ISREG(st.st_mode) &&
                sceIoRemove(path.c_str())>=0) {
                ++removed;
                bytes+=st.st_size;
            } else ++failed;
        }
        NerfSessionLog::Write("CLEANUP","scan="+std::to_string(status)+
            " removed="+std::to_string(removed)+" bytes="+std::to_string(bytes)+
            " failed="+std::to_string(failed),true);
    }""")

    edit(e / "VM/Frame.cpp", "ExpressionValue frameArgs[8];\n\t\tint argindex = 0, resultIndex = -1;",
         """ExpressionValue frameArgs[8];
        int argindex = 0, resultIndex = -1;
        if (func->NerfDispatch.Ready())
            resultIndex=func->NerfDispatch.BindNative(frameArgs,args,func->Properties);
        else""")

    # Tick has already checked the live probe and disabled-event masks.
    # Keep the level, deletion and Frame::Call guards.
    signature = "ExpressionValue VitaCallEvent(UObject* Context, EventName eventname, ExpressionValue* args, size_t count)"
    edit(e / "VM/ScriptCall.h", signature+";", signature[:-1]+", bool checkedTick=false);")
    p = e / "VM/ScriptCall.cpp"
    before, body = p.read_text().split(signature)
    body, after = body.split("\n#endif",1)
    body = once(body, "if (!Context->IsEventEnabled(eventname))",
                "if (!checkedTick && !Context->IsEventEnabled(eventname))")
    body = once(body, "if (auto actor = UObject::TryCast<UActor>(Context))",
                "if (auto actor = checkedTick ? static_cast<UActor*>(Context) : UObject::TryCast<UActor>(Context))")
    p.write_text(before+signature[:-1]+", bool checkedTick)"+body+"\n#endif"+after)
    a = e / "Packages/Engine/Actors"
    edit(a / "UActor.cpp", "VitaCallEvent(this, EventName::Tick, &vitaArg, 1);",
         "VitaCallEvent(this, EventName::Tick, &vitaArg, 1, true);")
    edit(a / "UActor.cpp", "TickAnimation(elapsed);\n\tif (engine->LaunchInfo.IsDeusEx())",
         """// An idle sequence has no animation work, except waking FinishAnim.
    if (engine->LaunchInfo.IsKnowWonder() || AnimRate()!=0.f || !(AnimFrame()>=0.f) ||
        (StateFrame && StateFrame->GetLatentState()==LatentRunState::FinishAnim))
        TickAnimation(elapsed);
    if (engine->LaunchInfo.IsDeusEx())""")
    edit(a / "UActor_Phys.cpp", "int mode = Physics();\n\t\tif (mode != PHYS_None)",
         """int mode = Physics();
        // No state transition is possible in the remaining empty substeps.
        if (mode==PHYS_None && (engine->LaunchInfo.ue1Version<400 || !PendingTouch()))
            break;
        if (mode != PHYS_None)""")

    # Loaded sequences are append-only. Remember the index, never an array pointer.
    p = e / "Packages/Engine/Resources/Mesh/UMesh.h"
    edit(p, """\t\tfor (MeshAnimSeq& seq : AnimSeqs)
\t\t\tif (seq.Name == name)
\t\t\t\treturn &seq;
\t\treturn !AnimSeqs.empty() ? AnimSeqs.data() : nullptr;
\t}""", """        if (lastSeq<AnimSeqs.size() && AnimSeqs[lastSeq].Name==name)
            return &AnimSeqs[lastSeq];
        for (size_t i=0;i<AnimSeqs.size();++i)
            if (AnimSeqs[i].Name==name) {
                lastSeq=i;
                return &AnimSeqs[i];
            }
        return !AnimSeqs.empty() ? AnimSeqs.data() : nullptr;
    }
    size_t lastSeq=0;""")

    # Profile only one tick per interval. Reset before the next sample.
    p = e / "Packages/Engine/Resources/Level/ULevel.cpp"
    s = once(p.read_text(), "void ULevel::TickActor(float elapsed, UActor* actor)", """namespace {
struct TickSample {
    bool active=false;
    unsigned calls=0, physics=0;
    uint64_t longest=0;
    UClass* cls=nullptr;
};
TickSample sample49;
}
void ULevel::TickActor(float elapsed, UActor* actor)""")
    s = once(s, "\tactor->Tick(elapsed);\n\n\t// Destroy", """    if (sample49.active) {
        auto& sample=sample49;
        ++sample.calls;
        sample.physics+=actor->Physics()!=0;
        const auto t=NerfFrameMetrics::Now();
        actor->Tick(elapsed);
        const auto us=NerfFrameMetrics::Now()-t;
        if (us>sample.longest) { sample.longest=us; sample.cls=actor->Class; }
    } else actor->Tick(elapsed);

    // Destroy""")
    s = once(s, "void ULevel::Tick(float elapsed, bool gamePaused)\n{", """void ULevel::Tick(float elapsed, bool gamePaused)
{
    static const int every=VitaConfigInt("tick_sample_every",120);
    if (every>0 && this==engine->Level && NerfFrameMetrics::frame%every==every-1) {
        sample49={};
        sample49.active=true;
    }""")
    p.write_text(once(s, "ticked = !ticked;", """ticked = !ticked;
    if (sample49.active && this==engine->Level) {
        sample49.active=false;
        NerfSessionLog::Write("TICK_SAMPLE","frame="+std::to_string(NerfFrameMetrics::frame)+
            " calls="+std::to_string(sample49.calls)+" physics="+std::to_string(sample49.physics)+
            " max_us="+std::to_string(sample49.longest)+" class="+
            (sample49.cls ? sample49.cls->Name.ToString() : "none"));
    }"""))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
