"""B57: preserve game callbacks while reducing redundant HUD geometry and load I/O."""
from pathlib import Path
import shutil
import sys
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    shutil.copyfile(Path(__file__).with_name("hud57.h"),v/"hud57.h")
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B56" not in s: raise RuntimeError(name)
        p.write_text(s.replace("B56-Aggressive","B57-HudPacing").replace("B56","B57"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,56)","NerfObsolete(item.d_name,57)")
    edit(v/"CMakeLists.txt",'"00.56"','"00.57"')
    with (v/"render.cfg").open("a") as f:
        f.write("\nhud_geometry_cache=1\nhud_offscreen_tiles=1\nhud_opaque_duplicates=1\nhud_loaded_exports=1\npace_guard_us=200\nmap_prefetch_mb=12\n")

    # Reuse numeric quad geometry, not a texture pointer or an old GL
    # command. Each frame still draws to its newly cleared framebuffer.
    p=v/"VitaRenderDevice.cpp"
    s=once(p.read_text(),'#include "matrix_cache50.h"','#include "matrix_cache50.h"\n#include "hud57.h"')
    a=s.index("void VitaRenderDevice::DrawTile(")
    b=s.index("void VitaRenderDevice::DrawComplexSurface(",a)
    body=s[a:b]
    body=once(body,"statTiles++;","""++NerfHud57::stats.calls;
    static const bool offscreen=VitaConfigInt("hud_offscreen_tiles",1)!=0;
    const bool changed=Info.bRealtimeChanged;
    if(offscreen && !changed && NerfHud57::Outside(X,Y,XL,YL,
            haveFrame ? frameX : width,haveFrame ? frameY : height)) {
        ++NerfHud57::stats.offscreen;
        return;
    }""")
    body=once(body,"const size_t first=batchVerts.size();", """static const bool reuse=VitaConfigInt("hud_geometry_cache",1)!=0;
    static const bool duplicates=VitaConfigInt("hud_opaque_duplicates",1)!=0;
    static NerfHud57::Geometry<BatchVertex> geometry;
    static auto lastFrame=frameCount;
    if(lastFrame!=frameCount){geometry.Begin();lastFrame=frameCount;}
    bool hit=false;
    const std::array<float,11> geomKey={x0,y0,x1,y1,u0,v0,u1,v1,r,g,b};
    auto* slot=reuse ? geometry.Next(geomKey,hit) : nullptr;
    if(reuse) {
        NerfHud57::stats.geometryHits+=hit;
        NerfHud57::stats.geometryMisses+=!hit;
    }
    // Only adjacent, identical, fully opaque tiles inside the same
    // already-open batch. No alpha/masked/modulated tile is discarded.
    const bool mayDrop=duplicates && !changed && BlendFor(key.flags)==BlendNone &&
        !(key.flags&(KeyMasked|KeyFont)) && batchVerts.size()>=6;
    if(hit && mayDrop && NerfHud57::SameQuad(batchVerts.data()+batchVerts.size()-6,slot->vertices)) {
        ++NerfHud57::stats.duplicates;
        return;
    }
    if(hit) {
        const size_t at=batchVerts.size();
        batchVerts.resize(at+6);
        std::memcpy(batchVerts.data()+at,slot->vertices,6*sizeof(BatchVertex));
        ++statTiles;++NerfHud57::stats.submitted;
        return;
    }
    ++statTiles;++NerfHud57::stats.submitted;
    const size_t first=batchVerts.size();""")
    body=once(body,"dst[5]={x0,y1,0.f,u0,v1,r,g,b,1.f};","""dst[5]={x0,y1,0.f,u0,v1,r,g,b,1.f};
    NerfHud57::Geometry<BatchVertex>::Store(slot,dst);""")
    s=s[:a]+body+s[b:]
    s=once(s,'NerfSessionLog::Write("MATRIX_CACHE","hits="+std::to_string(projection50.hits)+',
        '''const auto& hs=NerfHud57::stats;
            NerfSessionLog::Write("HUD_TILE","calls="+std::to_string(hs.calls)+
                " submitted="+std::to_string(hs.submitted)+" offscreen="+std::to_string(hs.offscreen)+
                " duplicates="+std::to_string(hs.duplicates)+" geometry_hits="+std::to_string(hs.geometryHits)+
                " geometry_misses="+std::to_string(hs.geometryMisses));
            NerfHud57::stats={};
            NerfSessionLog::Write("MATRIX_CACHE","hits="+std::to_string(projection50.hits)+''')
    p.write_text(s)

    # Avoid entering the delayed-load drain on hot HUD export hits when
    # the queue is provably empty. Existing load path for pending objects.
    p=e/"Package/PackageManager.h"
    edit(p,"void DelayLoadNow();","void DelayLoadNow();\n    bool NerfDelayQueueEmpty57() const { return delayLoads.empty(); }")
    p=e/"Package/Package.cpp"
    s=once(p.read_text(),"if (Packages->delayLoadActive == 0)\n\t\t\tPackages->DelayLoadNow();",
        """static const bool fastHud=VitaConfigInt("hud_loaded_exports",1)!=0;
        if (Packages->delayLoadActive == 0 &&
            !(fastHud && NerfHudWarm::active && Packages->NerfDelayQueueEmpty57()))
            Packages->DelayLoadNow();""")
    # Correct the existing out-of-range check; ==size is also invalid.
    s=once(s,"if ((size_t)index > ExportObjects.size())","if ((size_t)index >= ExportObjects.size())")
    p.write_text(s)

    # Measure actual script callbacks separately, retain exact execution.
    p=v/"NerfFrameMetrics.h"
    s=once(p.read_text(),"inline void ReportRender()", """inline uint64_t hudPlayer57=0,hudConsole57=0;
inline void ReportRender()""")
    s=once(s,'NerfSessionLog::Write("RENDER_COST",line);','''NerfSessionLog::Write("RENDER_COST",line);
    NerfSessionLog::Write("HUD_POST","frame="+std::to_string(frame)+
        " player_us="+std::to_string(hudPlayer57)+" console_us="+std::to_string(hudConsole57));
    hudPlayer57=hudConsole57=0;''')
    p.write_text(s)
    p=e/"Render/RenderCanvas.cpp"
    s=p.read_text()
    for target,field in [("engine->viewport->Actor()","hudPlayer57"),("engine->console","hudConsole57")]:
        old="do { auto arg50=ExpressionValue::ObjectValue(engine->canvas); VitaCallEvent("+target+", EventName::PostRender, &arg50, 1); } while (false);"
        s=once(s,old,old.replace("do {","do { NerfFrameMetrics::Scope cost(NerfFrameMetrics::"+field+");"))
    p.write_text(s)

    # Existing low-priority raw I/O worker: add one bounded map slot.
    # Never instantiate packages or UObjects off the engine thread.
    p=v/"NerfAssetPrefetch.h"
    s=once(p.read_text(),"std::array<Slot,3> slots;","std::array<Slot,4> slots;")
    s=once(s,'const char* names[]={"WarBots.u","NerfKids.u","NerfI.u"};',
        '''const char* names[]={"System/WarBots.u","System/NerfKids.u","System/NerfI.u","Maps/PM-Amateur.nrf"};
    static const size_t mapLimit=size_t(std::clamp(VitaConfigInt("map_prefetch_mb",12),0,24))*NerfCacheBudget::MiB;''')
    s=once(s,'s.path=game+"/System/"+names[i];','s.path=game+"/"+names[i];')
    s=once(s,"if(bytes>fileLimit || bytes>totalLimit-total","if(bytes>(i==3 ? mapLimit : fileLimit) || bytes>totalLimit-total")
    s=once(s,"pos+=size_t(n);","""pos+=size_t(n);
                // Yield between large map reads to avoid monopolizing the card.
                if(&s==&slots[3])sceKernelDelayThread(1000);""")
    s=once(s,'NerfSessionLog::Write("ASSET","multi-package prefetch scheduled bytes="+std::to_string(total));',
        '''NerfSessionLog::Write("ASSET","multi-package prefetch scheduled bytes="+std::to_string(total)+
        " map_bytes="+std::to_string(slots[3].data.size()));''')
    p.write_text(s)

    # Sleep most of the interval, then at most a short bounded spin.
    # No catch-up frames, no vsync, no changes in simulation delta.
    p=e/"Engine.cpp"
    s=once(p.read_text(),"sceKernelDelayThread(static_cast<unsigned>(remaining));",
        """static const unsigned guard=unsigned(std::clamp(VitaConfigInt("pace_guard_us",200),0,400));
            if(remaining>guard) sceKernelDelayThread(static_cast<unsigned>(remaining-guard));""")
    # Keep map load separately attributed, not hidden from frame metrics.
    s=once(s,"void Engine::LoadMap(const UnrealURL& url, const std::map<std::string, std::string>& travelInfo)\n{",
        """void Engine::LoadMap(const UnrealURL& url, const std::map<std::string, std::string>& travelInfo)
{
    struct Travel57 {
        uint64_t start=NerfFrameMetrics::Now(),bytes=0,io=0;
        Travel57(){VitaFileCounters(bytes,io);}
        ~Travel57(){
            try {
                uint64_t b=0,t=0;VitaFileCounters(b,t);
                NerfSessionLog::Write("TRAVEL_COST","load_us="+std::to_string(NerfFrameMetrics::Now()-start)+
                    " file_bytes="+std::to_string(b>=bytes?b-bytes:0)+
                    " file_us="+std::to_string(t>=io?t-io:0),true);
            } catch(...) {}
        }
    } travel57;""")
    p.write_text(s)
    print("B57: exact HUD geometry reuse, conservative tile rejection, callback attribution, bounded map prefetch and pacing guard.")
if __name__=="__main__":main(Path(sys.argv[1]))
