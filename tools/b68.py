"""B68: stage-aware HUD attribution, preserving original draw order and callbacks."""
from pathlib import Path
import sys
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    render=root/"src/engine/SurrealEngine/Render/RenderSubsystem.cpp"
    p=v/"NerfFrameMetrics.h"
    s=p.read_text()
    code=r'''// All HUD recording is on the engine thread. The 120-frame window
// matches RENDER_COST; sample clocks only one call in eight per bucket.
enum HudStage68 { HudOther68, HudPre68, HudOverlay68, HudPost68, HudStageCount68 };
enum HudKind68 { HudTile68, HudBatch68, HudActor68, HudKindCount68 };
struct HudBucket68 {
    uint64_t calls=0,samples=0,us=0,maxUs=0,vertices=0,offscreen=0,duplicate=0,hits=0,misses=0;
};
inline HudStage68 hudStage68=HudOther68;
inline HudBucket68 hudBuckets68[HudStageCount68][HudKindCount68]{};
inline bool HudAudit68(){static const bool enabled=VitaConfigInt("hud_audit",1)!=0;return enabled;}
struct HudStageScope68 {
    HudStage68 previous=hudStage68;
    explicit HudStageScope68(HudStage68 stage){hudStage68=stage;}
    ~HudStageScope68(){hudStage68=previous;}
};
struct HudSample68 {
    HudBucket68* bucket=nullptr;
    uint64_t begin=0;
    bool timed=false;
    explicit HudSample68(HudKind68 kind, bool active=true){
        if(!active || !HudAudit68())return;
        bucket=&hudBuckets68[hudStage68][kind];
        timed=(bucket->calls++ & 7u)==0;
        if(timed)begin=sceKernelGetSystemTimeWide();
    }
    ~HudSample68(){
        if(!timed)return;
        const uint64_t duration=sceKernelGetSystemTimeWide()-begin;
        ++bucket->samples;bucket->us+=duration;
        if(duration>bucket->maxUs)bucket->maxUs=duration;
    }
};
inline void ReportHud68(){
    if(!HudAudit68())return;
    const char* stages[]={"other","pre","overlays","post"};
    const char* kinds[]={"tile","batch","actor"};
    for(unsigned stage=0;stage<HudStageCount68;++stage)
        for(unsigned kind=0;kind<HudKindCount68;++kind){
            auto& b=hudBuckets68[stage][kind];
            if(!b.calls)continue;
            NerfSessionLog::Write("HUD_STAGE","frame="+std::to_string(frame)+
                " n=120 stage="+stages[stage]+" kind="+kinds[kind]+
                " calls="+std::to_string(b.calls)+" sampled="+std::to_string(b.samples)+
                " sample_us="+std::to_string(b.us)+" sample_max_us="+std::to_string(b.maxUs)+
                " vertices="+std::to_string(b.vertices)+" offscreen="+std::to_string(b.offscreen)+
                " duplicates="+std::to_string(b.duplicate)+" geometry_hits="+std::to_string(b.hits)+
                " geometry_misses="+std::to_string(b.misses));
            b={};
        }
}
'''
    s=once(s,"inline void ReportRender()",code+"\ninline void ReportRender()")
    s=once(s,'NerfSessionLog::Write("RENDER_COST",line);','NerfSessionLog::Write("RENDER_COST",line);\n    ReportHud68();')
    p.write_text(s)
    s=render.read_text()
    for field,stage in [("preRender","HudPre68"),("renderOverlays","HudOverlay68"),("postRender","HudPost68")]:
        anchor="NerfFrameMetrics::Scope perf(NerfFrameMetrics::"+field+");"
        s=once(s,anchor,"NerfFrameMetrics::HudStageScope68 stage68(NerfFrameMetrics::"+stage+"); "+anchor)
    render.write_text(s)
    render=render.with_name("RenderCanvas.cpp")
    s=render.read_text()
    s=once(s,"NerfFrameMetrics::Scope cost(NerfFrameMetrics::canvasActor);",
        "NerfFrameMetrics::Scope cost(NerfFrameMetrics::canvasActor);\n    NerfFrameMetrics::HudSample68 actor68(NerfFrameMetrics::HudActor68);")
    render.write_text(s)
    p=v/"VitaRenderDevice.cpp"
    s=p.read_text()
    a=s.index("void VitaRenderDevice::DrawTile(")
    b=s.index("void VitaRenderDevice::DrawComplexSurface(",a)
    body=s[a:b]
    pos=body.index("{")+1
    body=body[:pos]+"\n    NerfFrameMetrics::HudSample68 tile68(NerfFrameMetrics::HudTile68);"+body[pos:]
    for anchor,extra in [
        ("++NerfHud57::stats.offscreen;","if(tile68.bucket)++tile68.bucket->offscreen;"),
        ("++NerfHud57::stats.duplicates;","if(tile68.bucket)++tile68.bucket->duplicate;"),
        ("NerfHud57::stats.geometryMisses+=!hit;","if(tile68.bucket){tile68.bucket->hits+=hit;tile68.bucket->misses+=!hit;}")
    ]:
        body=once(body,anchor,anchor+"\n        "+extra)
    anchor="++NerfHud57::stats.submitted;"
    if body.count(anchor)!=2:raise RuntimeError("B68 tile submission count changed")
    body=body.replace(anchor,anchor+"\n        if(tile68.bucket)tile68.bucket->vertices+=6;")
    s=s[:a]+body+s[b:]
    a=s.index("void VitaRenderDevice::FlushPolygons(")
    b=s.index("void VitaRenderDevice::",a+len("void VitaRenderDevice::FlushPolygons("))
    body=s[a:b]
    anchor="if (count == 0)\n\t\treturn;"
    body=once(body,anchor,anchor+"\n    NerfFrameMetrics::HudSample68 batch68(NerfFrameMetrics::HudBatch68,batchKey.mode==Mode::Tiles);\n    if(batch68.bucket)batch68.bucket->vertices+=count;")
    p.write_text(s[:a]+body+s[b:])
    # A diagnostic drain after presentation, only on explicit opt-in.
    # This is wall-clock synchronization cost, not hardware GPU active time.
    p=v/"VitaGLQueue.h"
    s=p.read_text()
    anchor="vglSwapBuffers(GL_TRUE);"
    s=once(s,anchor,anchor+r'''
                    static const bool gpuDrain68=VitaConfigInt("gpu_drain_sample",0)!=0;
                    static unsigned gpuFrame68=0;
                    if(gpuDrain68 && (++gpuFrame68%120u)==0){
                        const auto start68=sceKernelGetSystemTimeWide();
                        glFinish();
                        NerfSessionLog::Write("GPU_DRAIN","swap_index="+std::to_string(gpuFrame68)+
                            " wait_us="+std::to_string(sceKernelGetSystemTimeWide()-start68)+
                            " diagnostic_only=1");
                    }''')
    p.write_text(s)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        p.write_text(p.read_text().replace("B66-Audit","B68-HudAudit").replace("B66","B68"))
    edit(v/"CMakeLists.txt",'"00.66"','"00.68"')
    edit(v/"vita_main.cpp","NerfOldLog(item.d_name,66)","NerfOldLog(item.d_name,68)")
    with (v/"render.cfg").open("a") as f:
        f.write("\nhud_audit=1\ngpu_drain_sample=0\n")
    print("B68: stage-aware HUD tile/flush/actor counts and sampled timing, optional GL completion stall; original rendering retained.")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
