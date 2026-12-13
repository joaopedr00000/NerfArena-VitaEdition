"""Apply LAB08's best measured mesh threshold to the playable B43 port."""
from pathlib import Path
import sys
from cortex_a9 import once


def main(root):
    vita = root / "vita"
    render = root / "src/engine/SurrealEngine/Render"
    for name in ("vita_main.cpp", "VitaConfig.h", "VitaRenderDevice.cpp", "NerfSessionLog.h"):
        p = vita / name
        text = p.read_text()
        if "B43" not in text:
            raise RuntimeError(f"Missing version in {name}")
        p.write_text(text.replace("B43-RenderWorkers", "B44-FrameTime").replace("B43", "B44"))
    for name, old, new in (("CMakeLists.txt", '"00.43"', '"00.44"'),
                           ("render.cfg", "mesh_stream_worker_min=384", "mesh_stream_worker_min=768")):
        p = vita / name
        p.write_text(once(p.read_text(), old, new))

    p = render / "VisibleMesh.cpp"
    s = p.read_text()
    # The mesh format uses unsigned bytes for both classic and LOD UVs.
    assert s.count("int i, float& u, float& v)") == 2
    s = s.replace("int i, float& u, float& v)", "int i, uint8_t& u, uint8_t& v)")
    s = once(s, "const MeshWedge& wedge=mesh->Wedges[face.Indices[i]]; size_t vbase=size_t(wedge.Vertex)+baseVertexOffset; size_t vindex=mesh->ReMapAnimVerts.empty()?vbase:mesh->ReMapAnimVerts[vbase];",
             """uint8_t u=0,v=0;
                    const size_t vindex=NerfStream::LodIndex(*mesh,baseVertexOffset,face,i,u,v);
                    if (vindex==size_t(-1)) {valid=false;break;}""")
    s = once(s, "wedge.U*uscale,wedge.V*vscale", "u*uscale,v*vscale")
    a = s.index("const MeshWedge& wedge = mesh->Wedges[face.Indices[i]];")
    b = s.index("nerfIndices[i]=vindex;", a)
    s = s[:a]+"""uint8_t u=0,v=0;
            const size_t vindex=NerfStream::LodIndex(*mesh,baseVertexOffset,face,i,u,v);
            if (vindex==size_t(-1)) { flushCpu(); return false; }
            """+s[b:]
    s = s.replace("vertices[i].UV = { wedge.U * uscale, wedge.V * vscale };",
             "vertices[i].UV = { u * uscale, v * vscale };",1)
    # Texture scratch grows across meshes. Never index stale entries from a larger mesh.
    a = s.index("bool VisibleMesh::DrawLodMesh(")
    b = s.index("bool VisibleMesh::DrawSkeletalMesh(",a)
    body = once(s[a:b], "UTexture* tex = (renderflags & PF_Environment)",
                """if (!(renderflags & PF_Environment) && size_t(material.TextureIndex)>=mesh->Textures.size())
            continue;
        UTexture* tex = (renderflags & PF_Environment)""")
    s = s[:a]+body+s[b:]
    s = s.replace("if (vindex0 >= mesh->Verts.size() || vindex1 >= mesh->Verts.size())\n\treturn false;",
                  """if (std::max(vindex0,vindex1) >= std::min(mesh->Verts.size(),mesh->Normals.size()))
    return false;""")
    s = s.replace("if (vindex2 >= mesh->Verts.size())\n\t\treturn false;",
                  "if (vindex2 >= std::min(mesh->Verts.size(),mesh->Normals.size()))\n        return false;")
    assert s.count("std::max(vindex0,vindex1)") == 2
    p.write_text(s)
    # UpdateTexture stamps the frame. Only a different animation frame needs a second call.
    p = render / "RenderCanvas.cpp"
    s = p.read_text()
    old = "UpdateTexture(Tex);\n\tTex = Tex->GetAnimTexture();\n\tUpdateTexture(Tex);"
    assert s.count(old) == 2
    p.write_text(s.replace(old, """if (Tex->FrameCounter != TextureFrameCounter) UpdateTexture(Tex);
    Tex = Tex->GetAnimTexture();
    if (!Tex) return;
    if (Tex->FrameCounter != TextureFrameCounter) UpdateTexture(Tex);"""))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
