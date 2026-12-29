"""Apply B75 to the prepared Nerf B74 tree. Preserve a replayable diff."""
from pathlib import Path
from difflib import unified_diff
import sys
import shutil
import re

tools = Path(__file__).resolve().parent
root = tools.parent / "work/flipendo"
base = root if "--prepared" in sys.argv else tools.parents[1] / "B74-ajustes/work/flipendo"
engine = "src/engine/SurrealEngine/"
diff = []

if "--install" in sys.argv:
    script=root/"vita/apply_fixes.sh"
    source=script.read_text(encoding="utf8")
    if "NERF_B75_PASS" not in source:
        hook='''# NERF_B75_PASS: run only after the project's B71, B73 and B74 passes.
if [[ ${2:-} == --nerf75 ]]; then
    exec python3 "$VITA_DIR/../../../tools/b75.py" --prepared
fi
'''
        pos=source.index("# The base Vita patch")
        script.write_text(source[:pos]+hook+source[pos:],encoding="utf8",newline="\n")
    sys.exit(0)

if base==root and "version=B75-CPU" in (root/"vita/NerfSessionLog.h").read_text():
    # Interrupted passes should fail instead of accepting an incomplete tree.
    assert (root/"vita/nerf75.h").read_bytes()==(tools/"nerf75.h").read_bytes()
    for line in (tools/"b75.patch").read_text(encoding="utf8").splitlines():
        if line.startswith("+++ b/"+engine):
            assert "nerf-b75:"+line[6:] in (root/line[6:]).read_text(encoding="utf8")
    sys.exit(0)

def edit(path, modify):
    old = (base / path).read_text(encoding="utf8")
    marker = "nerf-b75:"+path
    if marker in old: return
    new = modify(old)
    if new == old and path=="vita/NerfLogCleanup.h": return
    assert new != old, path
    if path.startswith(engine):
        new = "// "+marker+"\n"+new
    target = root / path
    if target.read_text(encoding="utf8") != new:
        if not Path(str(target)+".orig").exists():
            shutil.copyfile(base/path,str(target)+".orig")
        target.write_text(new, encoding="utf8", newline="\n")
    diff.extend(unified_diff(old.splitlines(True), new.splitlines(True), "a/"+path, "b/"+path))

def sub(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)

def session(s):
    s = s[:s.index('inline constexpr const char* Current')] + '''inline constexpr const char* Current=VITA_DATA_ROOT "/nerf.log";
''' + s[s.index('inline void Write'):]
    s = s[:s.index('    bool rotated')] + '''    // Start one durable log per launch, before the append-only writer opens.
    bool reset=false;
    if(FILE* f=std::fopen(Current,"w")) reset=std::fclose(f)==0;
''' + s[s.index('    const std::time_t now'):]
    return s.replace("B74-FreeRamp","B75-CPU").replace('rotation="+(rotated?', 'reset="+(reset?')

def profile(s):
    for a,b in (("cleanup_old_logs=0","cleanup_old_logs=1"),("hud_audit=1","hud_audit=0"),
                ("mover19_fix=0","mover19_fix=1")):
        s=sub(s,a,b)
    return s+"\nsteady_lights75=1\n"

edit("vita/NerfSessionLog.h",session)
edit("vita/NerfLogCleanup.h",lambda s:(tools/"log_cleanup.h").read_text())
edit("vita/vita_main.cpp",lambda s:s.replace("nerf-B74.log","nerf.log").replace("B74","B75")
     .replace("69 /* keep B69 */","75"))
edit("vita/VitaConfig.h",lambda s:s.replace("render-B74","render-B75"))
edit("vita/CMakeLists.txt",lambda s:s.replace("00.74","00.75"))
edit("vita/render.cfg",profile)

def include75(s):
    return '#include "nerf75.h"\n'+s

def shadow(s):
    return include75(s[:s.index('    auto bit=')]+'    Nerf75::horizontal(row,out,width);\n'+s[s.index('}\ninline void Vertical'):])

def lighting(s):
    s=include75(s)
    s=sub(s,'uintptr_t animatedKey = 0;', 'uintptr_t animatedKey = 0;\n            Nerf75::Group group;')
    s=sub(s,'if (VitaLightmapIncremental() && engine->LaunchInfo.IsKnowWonder() && lmindex.LightActors >= 0)', '''// nerf75-steady-base: additive Nerf lights can share the steady sum.
            // Reuse only immutable BSP geometry with identical coordinates.
            static const bool steady75=VitaConfigInt("steady_lights75",1)!=0;
            if (steady75 && VitaLightmapIncremental() && engine->LaunchInfo.IsNerfArenaBlast() &&
                model==engine->Level->Model && lmindex.LightActors>=0 &&
                lmtexture->VitaPointsValid && vitaTexels<=65536) {
                UActor** list=&model->Lights[lmindex.LightActors];
                for(unsigned i=0;list[i] && group.supported;++i) {
                    auto* l=list[i];
                    group.add(i,l->Light.VitaAnimated,l->Light.LastUpdate);
                }
                if(group.mixed() && (!lmtexture->SteadyLightColors.empty() ||
                   NerfCacheBudget::CanAllocate(vitaTexels*sizeof(vec3)))) {
                    steadyStamp=group.stamp;
                    anyAnimated=true;
                }
            }
            else if (VitaLightmapIncremental() && engine->LaunchInfo.IsKnowWonder() && lmindex.LightActors >= 0)''')
    s=sub(s,'lmtexture->SteadyAnimatedKey == animatedKey &&','lmtexture->SteadyAnimatedKey == animatedKey && lmtexture->NerfSteadyMask==group.mask &&')
    s=sub(s,'lmtexture->SteadyAnimatedKey = animatedKey;', 'lmtexture->SteadyAnimatedKey = animatedKey;\n                    lmtexture->NerfSteadyMask=group.mask;')
    s=sub(s,'lmtexture->VitaBounds.usable=false;', '''lmtexture->VitaBounds.usable=false;
                lmtexture->SteadyStamp=-1000; // coordinates changed''')
    s=sub(s,'Builder.LoadStaticLight(lmtexture->SteadyLightColors);','++Nerf75::baseHits;\n                    Builder.LoadStaticLight(lmtexture->SteadyLightColors);')
    s=sub(s,'Builder.SaveStaticLight(lmtexture->SteadyLightColors);','++Nerf75::baseBuilds;\n                    Builder.SaveStaticLight(lmtexture->SteadyLightColors);')
    s=sub(s,'predict && !TempDynLightList.empty() ? lmtexture->VitaRefreshUs : 0','predict ? lmtexture->VitaRefreshUs : 0')
    s=sub(s,'lmtexture->VitaRefreshUs=reusable && !TempDynLightList.empty()', 'lmtexture->VitaRefreshUs=reusable')
    s=sub(s,'NerfFrameMetrics::maxBuildMs=std::max(NerfFrameMetrics::maxBuildMs,rebuildMs);','''if(rebuildMs>NerfFrameMetrics::maxBuildMs) {
            NerfFrameMetrics::maxBuildMs=rebuildMs;
            Nerf75::peakPixels=count;
            Nerf75::peakMap=lightmapIndex;
            unsigned n=0;
            if(lmindex.LightActors>=0)
                while(model->Lights[lmindex.LightActors+n]) ++n;
            Nerf75::peakLights=n;
        }''')
    return s

def builder(s):
    # Both passes share the exact clipping, shadow and colour operations.
    s=sub(s,'if (effect!=LE_None && effect!=LE_Warp && effect!=LE_CloudCast && effect!=LE_NonIncidence)',
          '''if (effect!=LE_None && effect!=LE_Warp && effect!=LE_CloudCast && effect!=LE_NonIncidence &&
        effect!=LE_SlowWave && effect!=LE_FastWave && effect!=LE_TorchWaver &&
        effect!=LE_FireWaver && effect!=LE_WateryShimmer && effect!=LE_Searchlight &&
        effect!=LE_StaticSpot && effect!=LE_Spotlight)''')
    a=s.index('void LightmapBuilder::VitaAddStaticLights')
    b=s.index('void LightmapBuilder::AddDynamicLights',a)
    filtered=s[a:b]
    start=filtered.index('Shadow.Load(')
    end=filtered.index('AddLightContribution(light);')+len('AddLightContribution(light);')
    common=s[s.index('const auto span = ActiveSpan(light);'):s.index('AddLightContribution(light,span.first,span.count);')+len('AddLightContribution(light,span.first,span.count);')]
    return s[:a]+filtered[:start]+common+filtered[end:]+s[b:]

def rays(s):
    s=include75(s)
    s=sub(s,'for (UActor* actor : GetMovers())','const Nerf75::Segment<vec3> segment75(from,to);\n            for (UActor* actor : GetMovers())')
    return sub(s,'''if (actor == tracingActor || !actor->bBlockActors())
					continue;
				if (!VitaSegmentHitsBox(from, to, actor->Collision.Location, actor->Collision.Extents + vec3(2.0f)))''',
        '''if (actor == tracingActor) continue;
                const vec3 bounds75=actor->Collision.Extents+vec3(2.0f);
                if(segment75.outside(actor->Collision.Location,bounds75)) continue;
                if (!actor->bBlockActors() || !VitaSegmentHitsBox(from,to,actor->Collision.Location,bounds75))''')

def metrics(s):
    s=include75(s)
    s=sub(s,'max_light_us=%llu",','max_light_us=%llu steady_hits=%u steady_builds=%u peak_map=%u peak_texels=%u peak_lights=%u",')
    return sub(s,'U(maxLightMs*1000.0+0.5));','''U(maxLightMs*1000.0+0.5),Nerf75::baseHits,Nerf75::baseBuilds,
        Nerf75::peakMap,Nerf75::peakPixels,Nerf75::peakLights);
    Nerf75::baseHits=Nerf75::baseBuilds=Nerf75::peakMap=Nerf75::peakPixels=Nerf75::peakLights=0;''')

def vertex_lights(s):
    s=sub(s,'#include "LightSystem.h"','#include "LightSystem.h"\n#include "Packages/Engine/Actors/Brush/UMover.h"')
    s=sub(s,'LightTree.CollectLights(location, std::max(extents.x, std::max(extents.y, extents.z)));',
          '''const bool special75=actor->bSpecialLit();
    LightTree.CollectLights(location, std::max(extents.x, std::max(extents.y, extents.z)));''')
    s=sub(s,'light->bSpecialLit() == actor->bSpecialLit()', 'light->bSpecialLit() == special75')
    s=sub(s,'vec3 L = light->Location() - location;', 'const auto source75=light->Location();\n            vec3 L = source75 - location;')
    s=sub(s,'TraceAnyHit(light->Location(), location, actor,','TraceAnyHit(source75, location, actor,')
    return sub(s,'actor->TouchingLights.List.push_back(light);','''actor->TouchingLights.List.push_back(light);
                // InitVertexLight consumes only the first eight in collection order.
                // Mover lightmaps need the complete list, including later lights.
                if(actor->TouchingLights.List.size()==VertexLight::MaxLights &&
                   !UObject::TryCast<UMover>(actor)) break;''')

def tree(s):
    a=s.index('VitaFixed.resize(lightCount);')
    b=s.index('\n\t}',a)
    return include75(s[:a]+'''// A spawned projectile changes the live list without necessarily
        // changing a single fixed leaf. Invalidate all dynamic lists anyway.
        if(Nerf75::updateLeaves(VitaFixed,Lights)) TLAS.Root=-1;
        VitaFixedFor=Lights;
        ++Version;'''+s[b:])

def device(s):
    s=include75(s.replace("B74","B75"))
    s=sub(s,'static unsigned nerfVboNext=0,nerfVboGoodDraws=0;','static unsigned nerfVboNext=0,nerfVboGoodDraws=0,nerfLast75=0;')
    s=sub(s,'''for(auto& e:nerfVbo){
        if(e.fingerprint!=fingerprint || e.data.size()!=size_t(p.count) || std::memcmp(e.data.data(),p.vertices,bytes)!=0)continue;''',
          '''for(unsigned step=0;step<32;step++){
        const unsigned index=(nerfLast75+step)&31u;
        auto& e=nerfVbo[index];
        if(e.fingerprint!=fingerprint || e.data.size()!=size_t(p.count) || !Nerf75::equal(e.data.data(),p.vertices,bytes))continue;
        nerfLast75=index;''')
    s=sub(s,'changed = std::memcmp(scratch, lightmap.rgba.data(), count * 4) != 0;', 'changed = !Nerf75::equal(scratch,lightmap.rgba.data(),count*4);')
    s=sub(s,'if(rc==0)nerfVboTrial=false;', 'nerfVboTrial=false; // A failed unlink must never cause glFinish on every draw.')
    return s.replace('    const void* attrs[]={v->p0,v->p1,v->n0,v->n1,v->n1,v->uv};\n','').replace('    (void)attrs;\n','')

def light_cache(s):
    s=include75(s)
    s=sub(s,'inline std::array<Entry,96> entries;', '''inline std::array<Entry,96> entries;
// Four candidates per set with the same total allocation limit.
inline std::array<uint32_t,96> age{};
inline uint32_t clock75=0;
inline size_t victim(uint32_t sig) {
    const size_t base=(sig%24u)*4u;
    size_t slot=base;
    for(size_t i=base;i<base+4;i++) {
        if(!entries[i].valid) return i;
        if(clock75-age[i]>clock75-age[slot]) slot=i;
    }
    return slot;
}''')
    s=sub(s,'return Signature(key,points,shadow)%entries.size();','return victim(Signature(key,points,shadow));')
    s=sub(s,'entries[slot]=std::move(e);','age[slot]=++clock75;entries[slot]=std::move(e);')
    a=s.index('        slot=&entries[signature%entries.size()];')
    b=s.index('        static const bool revisit',a)
    s=s[:a]+'''        ++calls;
        const size_t base=(signature%24u)*4u;
        for(size_t i=base;i<base+4;++i) {
            auto& e=entries[i];
            if(!e.valid || std::memcmp(&e.key,&key,sizeof(key))!=0 ||
               e.points.size()!=size_t(n)*3 || e.shadow.size()!=size_t(n) ||
               e.result.size()!=size_t(n)) continue;
            if(!Nerf75::equal(e.points.data(),p,size_t(n)*3*sizeof(float)) ||
               !Nerf75::equal(e.shadow.data(),s,size_t(n)*sizeof(float))) continue;
            std::memcpy(r,e.result.data(),size_t(n)*sizeof(float));
            age[i]=++clock75;
            hit=true;++hits;break;
        }
        if(!hit)slot=&entries[victim(signature)];
'''+s[b:]
    return sub(s,'slot->valid=true;slot->stable=stable;', 'age[slot-entries.data()]=++clock75;\n            slot->valid=true;slot->stable=stable;')

def mesh(s):
    # Skip complete opaque runs on the second pass, before material setup.
    a=s.index('bool VisibleMesh::DrawMesh(VisibleFrame* frame, UActor* actor, UActor* lightLocationActor')
    b=s.index('bool VisibleMesh::DrawMeshDX(',a) if 'bool VisibleMesh::DrawMeshDX(' in s[a:] else len(s)
    part=s[a:b]
    for test in ('mesh->Tris[fi+1].TextureIndex==tri.TextureIndex && mesh->Tris[fi+1].PolyFlags==tri.PolyFlags',
                 'faces[fi+1].MaterialIndex==face.MaterialIndex'):
        key='// We already drew the opaque surface'
        pos=part.index(key)
        limit='mesh->Tris.size()' if test.startswith('mesh') else 'faces.size()'
        part=part[:pos]+f'''// Same material and actor flags: the whole consecutive run is opaque.
            while(fi+1<{limit} && {test}) ++fi;'''+part[pos+len(key):]
    part=re.sub(r'(\tif \(actor->bNoSmooth\(\)\) (polyflags|polyFlags) \|= PF_NoSmooth;\n)([^\n]*\n){0,5}?\1',
                lambda m:m.group(0)[:-len(m.group(1))],part)
    part=part.replace('FindAttachmentPoints(mesh, ObjectToWorld, vertexOffsets, t0, t1);',
        '''if (auto* pawn75=UObject::TryCast<UPawn>(actor); pawn75 && pawn75->Weapon() && pawn75->Weapon()->ThirdPersonMesh())
        FindAttachmentPoints(mesh, ObjectToWorld, vertexOffsets, t0, t1);''')
    part=sub(part,'attachmentTris.push_back((ObjectToWorld * vec4(vertex, 1.0f)).xyz());',
        '''attachmentTris.push_back((ObjectToWorld * vec4(vertex, 1.0f)).xyz());
            if(attachmentTris.size()>=3) return; // only the first attachment is consumed''')
    part=part.replace('engine->render->Mesh.envmap = nullptr;', '''engine->render->Mesh.envmap = nullptr;
    UTexture* fallback75=nullptr;
    bool searched75=false;''')
    for collection in ('Textures','Materials'):
        start=part.index('for (int j = 0; j < mesh->'+collection+'.size(); j++)')
        end=part.index('\n\t\t\t}',start)
        part=part[:start]+'''if(!searched75) {
                    searched75=true;
                    for(size_t j=mesh->'''+collection+'''.size();j>0;--j) {
                        fallback75=actor->GetMultiskin(int(j-1));
                        if(fallback75)break;
                    }
                }
                tex=fallback75;'''+part[end:]
    return s[:a]+part+s[b:]

def vis(s):
    s=sub(s,'    UTexture* texture = surface.Material ? surface.Material : engine->LevelInfo->DefaultTexture();\n','')
    s=sub(s,'// Add bsp node actors to the visible set','''// Fetch immutable child nodes while processing the live actors.
    auto& nodes75=engine->Level->Model->Nodes;
    if(size_t(node->Front)<nodes75.size()) __builtin_prefetch(nodes75.data()+node->Front);
    if(size_t(node->Back)<nodes75.size()) __builtin_prefetch(nodes75.data()+node->Back);
    // Add bsp node actors to the visible set''')
    s=sub(s,'{ VITA_PROBE(ProcNodeSurface); const bool cameraFront', '''if(size_t(polynode->Plane)<nodes75.size()) __builtin_prefetch(nodes75.data()+polynode->Plane);
        { VITA_PROBE(ProcNodeSurface); const bool cameraFront''')
    return s

def clip(s):
    # The projection loop has already established the first failing plane.
    s=sub(s,'bool inside = true;\n\t\tfor (int i = 0; i < n; i++)','''bool inside = !(fastInside && !pointIndex && mainPlane && plane==firstPlane);
        if(inside) for (int i = 0; i < n; i++)''')
    return sub(s,'(int)std::floor(minX + 0.5f) - 1','(int)(minX + 0.5f) - 1') # negative results clamp to 0

def io(s):
    # Reuse a large already-read block when converting to a whole-file cache.
    return sub(include75(s),'const bool vitaSlurpOk = DeviceRead(0, whole.data(), (size_t)length) == (size_t)length;',
        '''const bool vitaSlurpOk = Nerf75::completeFile(whole.data(),size_t(length),
            cache.data(),cacheStart,cacheLength,[&](size_t pos,uint8_t* dst,size_t bytes) {
                return DeviceRead(pos,dst,bytes)==bytes;
            });''')

def canvas(s):
    # One property lookup per palette and per change, with live texture data.
    s=s.replace('if (Tex->Palette())\n\t\ttexinfo.Palette = (TextureColor*)Tex->Palette()->Colors.data();',
        'if (auto* palette75=Tex->Palette())\n\t\ttexinfo.Palette = (TextureColor*)palette75->Colors.data();')
    s=s.replace('texinfo.bRealtimeChanged = Tex->TextureModified;\n\tif (Tex->TextureModified)',
        'texinfo.bRealtimeChanged = Tex->TextureModified;\n\tif (texinfo.bRealtimeChanged)')
    return s.replace('#include "NerfFrameMetrics.h"\n#include "VitaConfig.h"','#include "NerfFrameMetrics.h"')

def wave(s):
    s=sub(s,'''if(parallel && args.size>=minimum && !VitaJobs::asyncActive &&
       (fn==&LightEffect::NoneEffect || fn==&LightEffect::NonIncidenceEffect ||
        fn==&LightEffect::CylinderEffect || fn==&LightEffect::ShellEffect))''',
          'if(parallel && pure && args.size>=minimum && !VitaJobs::asyncActive)')
    s=sub(s,'''if (effect <= LE_Unused)
		(this->*Effects[effect])(&args);
	else
		NoneEffect(&args);''','(this->*fn)(&args);')
    a=s.index('void LightEffect::SlowWaveEffect(')
    b=s.index('void LightEffect::FastWaveEffect(',a)
    c=s.index('\n}',b)+2
    one=s[a:b]
    loop=one[one.index('vec3 L ='):one.rindex('\n\t}')]
    # Workers only read an immutable snapshot and the initialized lookup tables.
    return s[:a]+'''template<class Sample>
static void NerfWave75(int size,Sample sample) {
    static const bool jobs=VitaConfigInt("light_jobs",1)!=0;
    if(size<1024 || !jobs || VitaJobs::asyncActive || VitaJobs::AnyLane()) {
        sample(0,size);
        return;
    }
    struct Job { Sample* run; int size; } job{&sample,size};
    VitaJobs::Run([](void* raw,int part) {
        auto& j=*static_cast<Job*>(raw);
        (*j.run)(j.size*part/3,j.size*(part+1)/3);
    },&job,3);
}
''' + one[:one.index('float timeOffset')] + '''const float timeOffset = args->light->Level()->TimeSeconds() *
        (args->light->LightEffect()==LE_FastWave ? 4.0f : 2.0f);
    NerfWave75(size,[=](int begin,int end) {
    for (int i=begin;i<end;++i) {
        '''+loop+'''
    }
    });
}
void LightEffect::FastWaveEffect(LightEffectArgs* args) { SlowWaveEffect(args); }
'''+s[c:]

edit("vita/NerfShadowBlur.h",shadow)
edit("vita/NerfFrameMetrics.h",metrics)
edit("vita/VitaRenderDevice.cpp",device)
edit("vita/NerfLightCache.h",light_cache)
edit(engine+"Light/LightSystem.h",lambda s:sub('#include <array>\n'+s,'uintptr_t SteadyAnimatedKey = 0;', 'uintptr_t SteadyAnimatedKey = 0;\n    std::array<uint32_t,8> NerfSteadyMask{};'))
edit(engine+"Light/LightSystem.cpp",vertex_lights)
edit(engine+"Light/LightActorTree.cpp",tree)
edit(engine+"Light/LightSystem_Light.cpp",lighting)
edit(engine+"Light/LightmapBuilder.cpp",builder)
edit(engine+"Light/LightEffect.cpp",wave)
edit(engine+"Collision/TopLevel/TraceTest.cpp",rays)
edit(engine+"Render/VisibleMesh.cpp",mesh)
edit(engine+"Render/VisibleFrame.cpp",vis)
edit(engine+"Render/RenderCanvas.cpp",canvas)
edit("vita/VitaClipperPolygon.h",clip)
edit(engine+"Utils/File.cpp",io)
shutil.copyfile(tools/"nerf75.h",root/"vita/nerf75.h")
(tools/"b75.patch").write_text("".join(diff),encoding="utf8",newline="\n")
if base!=root:
    workflow=Path(".github/workflows/vita.yml")
    ci=(base.parents[1]/workflow).read_text(encoding="utf8")
    ci=ci.replace("B74","B75").replace("00.74","00.75").replace("cleanup_old_logs=0","cleanup_old_logs=1 steady_lights75=1 mover19_fix=1").replace("hud_audit=1","hud_audit=0")
    ci=ci.replace("experimental/b70-gameplay","experimental/b75-cpu").replace("-DVITA_LTO=ON ", "-DVITA_LTO=ON -DVITA_AGGRESSIVE=ON ")
    (tools.parent/workflow).write_text(ci,encoding="utf8",newline="\n")
