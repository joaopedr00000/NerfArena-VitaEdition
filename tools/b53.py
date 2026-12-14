"""B53 indexed opaque meshes, with one frame-owned index stream per draw."""
from pathlib import Path
import sys
from cortex_a9 import edit, once

def main(root):
    v=root/"vita"
    e=root/"src/engine/SurrealEngine"
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B52" not in s: raise RuntimeError(name)
        p.write_text(s.replace("B52-Physics","B53-Indexed").replace("B52","B53"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,52)","NerfObsolete(item.d_name,53)")
    edit(v/"CMakeLists.txt",'"00.52"','"00.53"')
    edit(v/"render.cfg","walk_retry_guard=1","walk_retry_guard=0\ngpu_indexed=1")
    # No saved iterations over 23040 frames. Drop the per-attempt state
    # snapshots in the normal path, preserving the experimental opt-in.
    edit(e/"Packages/Engine/Actors/UActor_PhysWalking.cpp",
         'VitaConfigInt("walk_retry_guard",1)', 'VitaConfigInt("walk_retry_guard",0)')
    edit(e/"Packages/Engine/Actors/UActor_PhysWalking.cpp",
         'const vec3 beforeVelocity=Velocity(),beforeAccel=Acceleration();',
         'const vec3 beforeVelocity=wall ? Velocity() : vec3(0.f),beforeAccel=wall ? Acceleration() : vec3(0.f);')
    sig="NerfGpuReserve(SceneNode*,TextureInfo&,uint32_t,unsigned,float&,float&"
    for p in (e/"RenderDevice/RenderDevice.h",v/"VitaRenderDevice.h"):
        edit(p,sig+")",sig+",const uint16_t*,unsigned)")
    edit(v/"VitaRenderDevice.h","unsigned nerfDirectCount = 0;", """unsigned nerfDirectCount = 0;
    const uint16_t* nerfElements = nullptr;
    unsigned nerfElementCount = 0;""")
    p=v/"VitaRenderDevice.cpp"
    s=once(p.read_text(),"unsigned triangles, float& um, float& vm)",
        "unsigned triangles, float& um, float& vm, const uint16_t* elements, unsigned unique)")
    s=once(s,"nerfDirectCount = triangles * 3;", """nerfDirectCount = elements ? unique : triangles*3;
    nerfElementCount = elements ? triangles*3 : 0;
    // Keep copies in the recording slot, never point GL at an evictable cache.
    nerfElements = elements ? static_cast<const uint16_t*>(
        gl->Keep(elements,nerfElementCount*sizeof(uint16_t))) : nullptr;""")
    s=once(s,"const NerfGpuVertex* vertices;\n    GLsizei count;", """const NerfGpuVertex* vertices;
    const uint16_t* elements;
    GLsizei count,elementCount;""")
    s=once(s,"p.failed=&nerfDrawFailed;", """p.elements=nerfElements;
    p.elementCount=GLsizei(nerfElementCount);
    p.failed=&nerfDrawFailed;""")
    s=once(s,"nerfDirect=nullptr;nerfDirectCount=0;", """nerfDirect=nullptr;nerfDirectCount=0;
    nerfElements=nullptr;nerfElementCount=0;""")
    draw="glDrawArrays(GL_TRIANGLES,0,p.count);"
    if s.count(draw)!=2: raise RuntimeError("expected two programmable draws")
    s=s.replace(draw,"drawMesh53();")
    s=once(s,"const GLuint vbo=NerfLookupGpuVertices(p);","""const auto drawMesh53=[&] {
        if(p.elements)glDrawElements(GL_TRIANGLES,p.elementCount,GL_UNSIGNED_SHORT,p.elements);
        else glDrawArrays(GL_TRIANGLES,0,p.count);
    };
    const GLuint vbo=NerfLookupGpuVertices(p);""")
    s=once(s,"std::to_string(NerfMeshWork::stats.topologyTris));",
           """std::to_string(NerfMeshWork::stats.topologyTris)+
                " indexed_draws="+std::to_string(NerfMeshWork::stats.indexedDraws)+
                " vertices_saved="+std::to_string(NerfMeshWork::stats.verticesSaved));""")
    p.write_text(s)

if __name__=="__main__":
    main(Path(sys.argv[1]))
