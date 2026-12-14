"""B48: reduce CPU mesh work, HUD copies and fully occluded span work."""
from pathlib import Path
import sys
from cortex_a9 import once, edit


def twice(s, old, new):
    if s.count(old) != 2:
        raise ValueError(old)
    return s.replace(old, new)


def main(root):
    v = root / "vita"
    render = root / "src/engine/SurrealEngine/Render"
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = v / name
        s = p.read_text()
        if "B47" not in s:
            raise RuntimeError(name)
        p.write_text(s.replace("B47-Visibility", "B48-Mesh").replace("B47", "B48"))
    edit(v / "CMakeLists.txt", '"00.47"', '"00.48"')
    with (v / "render.cfg").open("a") as f:
        f.write("\ncpu_face_limit=32\n")

    # The two Vita Gouraud consumers only read position, UV, light and alpha.
    device = v / "VitaRenderDevice.cpp"
    s = device.read_text()
    for name in ("DrawGouraudTriangles", "DrawGouraudPolygon"):
        body = s.split("void VitaRenderDevice::"+name+"(", 1)[1].split("\n}", 1)[0]
        if "Fog" in body:
            raise ValueError("Review CPU vertex fog before changing Vita output")
    start = s.index("const BatchVertex quad[6]", s.index("void VitaRenderDevice::DrawTile("))
    end = s.index("\n}", start)
    device.write_text(s[:start]+"""const size_t first=batchVerts.size();
    batchVerts.resize(first+6);
    auto* dst=batchVerts.data()+first;
    dst[0]={x0,y0,0.f,u0,v0,r,g,b,1.f};
    dst[1]={x1,y0,0.f,u1,v0,r,g,b,1.f};
    dst[2]={x1,y1,0.f,u1,v1,r,g,b,1.f};
    dst[3]=dst[0];
    dst[4]=dst[2];
    dst[5]={x0,y1,0.f,u0,v1,r,g,b,1.f};"""+s[end:])
    edit(render / "RenderCanvas.cpp", "TextureInfo texinfo=lastGlyphInfo;",
         "TextureInfo& texinfo=lastGlyphInfo;")

    p = render / "VisibleMesh.cpp"
    s = twice(p.read_text(), "vec4 fog; unsigned mask=0; bool fogValid=false;", "unsigned mask=0;")
    s = twice(s, "        if(!v.fogValid) { v.fog=vertexLight.GetVertexFog(v.point); v.fogValid=true; }", "")
    s = twice(s, "size_t nerfIndices[3]{};", """const unsigned variant=((renderflags&PF_Unlit)?1u:0u)|((renderflags&PF_TwoSided)?2u:0u);""")
    s = twice(s, "            nerfIndices[i]=vindex;\n", "")
    s = twice(s, "normals[i] = cached.normal;", """normals[i] = cached.normal;
            if (cacheLight && vindex<cache.size()) {
                shade(cached,variant);
                vertices[i].Light=cached.lights[variant];
            } else {
                vertices[i].Light=vertexLight.GetVertexLight(cached.point,cached.normal,
                    (variant&1)!=0,(variant&2)!=0);
            }
            if (opacity!=1.f) vertices[i].Fog=vec4(0.f);""")
    # Lighting has already been evaluated on the first visit to each corner.
    for _ in range(2):
        a=s.index("for (int i = 0; i < 3; i++)\n\t\t{\n            const unsigned variant=")
        b=s.index("KW::ApplyOpacityVertices(opacity, vertices, 3);",a)
        s=s[:a]+"if (opacity!=1.f) "+s[b:]
    s = twice(s, "KW::ApplyOpacityFlags(opacity, renderflags);",
              "if (opacity!=1.f) KW::ApplyOpacityFlags(opacity, renderflags);")
    s = twice(s, "if (!cpuBatch || !renderFast || cpu.count==cpu.limit)",
              """static const unsigned limit=unsigned(std::clamp(VitaConfigInt("cpu_face_limit",32),1,32));
        if (!cpuBatch || !renderFast || cpu.count==limit)""")
    # Avoid rebuilding a camera matrix for every reflective triangle.
    s = twice(s, "bool streamAvailable = stream && renderFast;", """bool streamAvailable = stream && renderFast;
    mat3 envRotation;
    bool haveRotation=false;""")
    s, suffix = s.split("bool VisibleMesh::DrawSkeletalMesh(", 1)
    s = twice(s, "mat3 rotmat = mat3(frame->Frame.WorldToView * frame->Frame.ObjectToWorld);",
              """if (!haveRotation) {
                envRotation=mat3(frame->Frame.WorldToView * frame->Frame.ObjectToWorld);
                haveRotation=true;
            }
            const auto& rotmat=envRotation;""")
    s += "bool VisibleMesh::DrawSkeletalMesh(" + suffix
    p.write_text(s)

    # Only remove trailing closed rows. Advancing the starting row would
    # alter the sequence of floating-point additions on the remaining edges.
    p = v / "VitaClipperPolygon.h"
    s = once(p.read_text(), "const int bottom = std::min((int)(maxY + 0.5f), ViewportHeight);",
             """int bottom = std::min((int)(maxY + 0.5f), ViewportHeight);
    if (VitaUseBits)
        while (bottom>top && VitaBits.RowClosed(bottom-1)) --bottom;""")
    p.write_text(s)

    p = v / "NerfFrameMetrics.h"
    s = once(p.read_text(), "inline void ReportRender()", """inline unsigned slowCanvas=0, slowPost=0, slowGL=0, slowOpaque=0;
inline void ReportRender()""")
    s = once(s, 'gameplay_skipped=%u",', 'gameplay_skipped=%u slow_canvas=%u slow_post=%u slow_gl=%u slow_opaque=%u",')
    s = once(s, "slowTick,gameplaySkipped);", """slowTick,gameplaySkipped,
        slowCanvas,slowPost,slowGL,slowOpaque);
    slowCanvas=slowPost=slowGL=slowOpaque=0;""")
    p.write_text(once(s, "slowTick+=tick>=8000;", """slowTick+=tick>=8000;
            slowCanvas+=canvasActor-prevCanvas>=4000;
            slowPost+=postRender>=4000;
            slowGL+=glWait>=1000;
            slowOpaque+=opaque-prevOpaque>=4000;"""))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
