"""B50: exact projection reuse and sampled actor-stage costs."""
from pathlib import Path
import shutil
import sys
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    for name in ("matrix_cache50.h","tick_breakdown50.h"):
        shutil.copyfile(Path(__file__).with_name(name),v/name)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B49" not in s: raise RuntimeError(name)
        p.write_text(s.replace("B49-CPU","B50-Hotpath").replace("B49","B50"))
    edit(v/"CMakeLists.txt",'"00.49"','"00.50"')
    # Preserve older measured configurations and logs for paired tests.
    # The explicit B49 cleanup option remains available, but opt in.
    p=v/"render.cfg"
    s=once(p.read_text(),"cleanup_old_versions=1","cleanup_old_versions=0")
    p.write_text(s+"\nprojection_cache=1\nmesh_rotation_reuse=1\ntick_breakdown=1\n")
    p=v/"vita_main.cpp"
    edit(p,'VitaConfigInt("cleanup_old_versions",1)','VitaConfigInt("cleanup_old_versions",0)')
    edit(p,"NerfObsolete(item.d_name,49)","NerfObsolete(item.d_name,50)")

    # Never skip SetSceneNode, FlushBatch, depth changes or view updates.
    # Only memoize the original projection calculation, keyed by all
    # its numeric inputs, including the two matrix-layout switches.
    p=v/"VitaRenderDevice.cpp"
    s=once(p.read_text(),'#include "mesh_work_stats.h"','#include "mesh_work_stats.h"\n#include "matrix_cache50.h"\nstatic NerfMatrix50::Cache<4> projection50;')
    a=s.index("void VitaRenderDevice::LoadMatrixes(SceneNode* Frame)")
    b=s.index("void VitaRenderDevice::SetSceneNode",a)
    body=s[a:b]
    old="""\tfloat aspect = Frame->FY / Frame->FX;
\tfloat rprojz = (float)std::tan(radians(Frame->FovAngle) * 0.5f);

\tmat4 projection = mat4::frustum(-rprojz, rprojz, -aspect * rprojz, aspect * rprojz, 1.0f, 32768.0f, handedness::left, clipzrange::negative_positive_w);
\tif (settings.flipY)
\t\tprojection = mat4::scale(1.0f, -1.0f, 1.0f) * projection;
\tmat4 view = Frame->WorldToView * Frame->ObjectToWorld;

\tif (!columnMajor)
\t{
\t\tprojection = mat4::transpose(projection);
\t\tview = mat4::transpose(view);
\t}
\tstd::memcpy(projectionMatrix, projection.matrix, sizeof(projectionMatrix));"""
    new="""    auto build=[&](float* out){
        float aspect = Frame->FY / Frame->FX;
        float rprojz = (float)std::tan(radians(Frame->FovAngle) * 0.5f);
        mat4 projection = mat4::frustum(-rprojz, rprojz, -aspect * rprojz, aspect * rprojz, 1.0f, 32768.0f, handedness::left, clipzrange::negative_positive_w);
        if (settings.flipY)
            projection = mat4::scale(1.0f, -1.0f, 1.0f) * projection;
        if (!columnMajor) projection = mat4::transpose(projection);
        std::memcpy(out,projection.matrix,sizeof(projectionMatrix));
    };
    static const bool cache=VitaConfigInt("projection_cache",1)!=0;
    if(cache) {
        projection50.get({NerfMatrix50::Bits(Frame->FX),NerfMatrix50::Bits(Frame->FY),
            NerfMatrix50::Bits(Frame->FovAngle),unsigned(settings.flipY)|(unsigned(columnMajor)<<1)},
            projectionMatrix,build);
    } else build(projectionMatrix);
    mat4 view = Frame->WorldToView * Frame->ObjectToWorld;
    if (!columnMajor) view=mat4::transpose(view);"""
    body=once(body,old,new)
    s=s[:a]+body+s[b:]
    s=once(s,'NerfSessionLog::Write("MESH_WORK","parallel_batches="+std::to_string(NerfMeshWork::stats.parallelBatches)+',
        '''NerfSessionLog::Write("MATRIX_CACHE","hits="+std::to_string(projection50.hits)+
                " misses="+std::to_string(projection50.misses));
            projection50.hits=projection50.misses=0;
            NerfSessionLog::Write("MESH_WORK","parallel_batches="+std::to_string(NerfMeshWork::stats.parallelBatches)+''')
    p.write_text(s)

    # Reuse identical actor rotation in the position and normal transforms.
    # No approximation, same matrix multiplication association.
    p=e/"Render/VisibleMesh.cpp"
    s=p.read_text()
    old="""mat4 objectToWorld = mat4::translate(actor->Location() + actor->PrePivot()) * Coords::Rotation(actor->Rotation()).ToMatrix() * mat4::scale(actor->DrawScale());"""
    s=once(s,old,"""static const bool reuseRotation=VitaConfigInt("mesh_rotation_reuse",1)!=0;
    const mat4 actorRotation=Coords::Rotation(actor->Rotation()).ToMatrix();
    mat4 objectToWorld = mat4::translate(actor->Location() + actor->PrePivot()) * actorRotation * mat4::scale(actor->DrawScale());""")
    s=once(s,"mat3(Coords::Rotation(actor->Rotation()).ToMatrix() * Coords::Rotation(mesh->RotOrigin).ToMatrix())",
           "mat3((reuseRotation ? actorRotation : Coords::Rotation(actor->Rotation()).ToMatrix()) * Coords::Rotation(mesh->RotOrigin).ToMatrix())")
    p.write_text(s)

    # Stage costs for the same sampled tick used by B49, not every frame.
    # Actor behavior and call order stay unchanged.
    p=e/"Packages/Engine/Actors/UActor.cpp"
    s=p.read_text()
    s=once(s,'#include "Precomp.h"','#include "Precomp.h"\n#include "NerfFrameMetrics.h"\n#include "tick_breakdown50.h"')
    a=s.index("void UActor::Tick(float elapsed)")
    b=s.index("\nbool UActor::Move(",a)
    body=s[a:b]
    for old,stage in [
        ("TickAnimation(elapsed);","Animation"),
        ("VitaCallEvent(this, EventName::Tick, &vitaArg, 1, true);","ScriptTick"),
        ("StateFrame->Tick();","State"),
        ("TickPhysics(elapsed);","Physics"),
        ("CallEvent(this, EventName::Timer);","Timer")]:
        # The pinned port preserves both physics orderings (UE1 and
        # KnowWonder). Instrument both sites without changing their guards.
        expected=2 if stage=="Physics" else 1
        if body.count(old)!=expected:
            raise RuntimeError(f"B50 {stage}: expected {expected} call sites, got {body.count(old)}")
        body=body.replace(old,"NerfTick50::Measure(NerfTick50::"+stage+
            ",NerfFrameMetrics::Now,[&](){"+old+"});")
    p.write_text(s[:a]+body+s[b:])
    p=e/"Packages/Engine/Resources/Level/ULevel.cpp"
    s=once(p.read_text(),'#include "NerfFrameMetrics.h"','#include "NerfFrameMetrics.h"\n#include "tick_breakdown50.h"')
    s=once(s,"sample49.active=true;","""sample49.active=true;
        static const bool breakdown=VitaConfigInt("tick_breakdown",1)!=0;
        if(breakdown) NerfTick50::Begin();""")
    s=once(s,"sample49.active=false;","""sample49.active=false;
        if(NerfTick50::active) {
            NerfTick50::End();
            const auto& st=NerfTick50::stages;
            std::string line="frame="+std::to_string(NerfFrameMetrics::frame);
            const char* names[]={"anim","script_tick","state","physics","timer"};
            for(unsigned i=0;i<NerfTick50::Count;++i) {
                line+=" "+std::string(names[i])+"_us="+std::to_string(st[i].us)+
                    " "+names[i]+"_calls="+std::to_string(st[i].calls)+
                    " "+names[i]+"_max_us="+std::to_string(st[i].max);
            }
            NerfSessionLog::Write("TICK_BREAKDOWN",line);
        }""")
    p.write_text(s)
    print("B50: exact projection reuse, actor rotation reuse, sampled tick breakdown and opt-in old-version cleanup.")
if __name__=="__main__":main(Path(sys.argv[1]))
