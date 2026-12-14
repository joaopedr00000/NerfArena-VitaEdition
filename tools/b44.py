"""Apply LAB08's best measured mesh threshold to the playable B43 port."""
from pathlib import Path
import sys
from cortex_a9 import once


def tune_sweeps(collision, work):
    p = collision / "BottomLevel/TraceAABBModel.cpp"
    s = p.read_text()
    # Standalone host oracle for exact comparisons, never compiled into the VPK.
    (work / "b43-sweep.cpp").write_text(s)
    a = s.index("// Grab the hull planes")
    b = s.index("// Retain only numeric planes", a)
    s = s[:a]+"""// Check in the original order and stop fetching planes as soon
                // as this hull is ruled out. Only surviving hulls need bevels.
                planes.clear();
                bool rejected=false;
                for (int i=0;i<hullPlanesCount;++i) {
                    const int32_t index=hullIndexList[i];
                    const auto& source=Model->Nodes[index & ~0x40000000];
                    dvec4 plane(source.PlaneX,source.PlaneY,source.PlaneZ,source.PlaneW);
                    if (index & 0x40000000) plane=-plane;
                    if (!cursor.ClipPlane(plane)) {
                        rejected=true;
                        break;
                    }
                    planes.push_back(plane);
                }

                """+s[b:]
    s = once(s, "// One pop may enqueue two children.", """// Leaves have no child plane to classify.
            if (node->Front<0 && node->Back<0) continue;
            // One pop may enqueue two children.""")
    s = once(s, "int startSide=side(origin),endSide=side(target);",
             """const int startSide=side(origin);
            // An overlapping start already visits both sides. A sole child
            // on the start side is also unconditional.
            const bool needEnd=(startSide>0 && node->Front>=0) ||
                               (startSide<0 && node->Back>=0);
            const int endSide=needEnd ? side(target) : startSide;""")
    p.write_text(s)
    p = collision / "TopLevel/TraceTest.cpp"
    s = once(p.read_text(), "// Sort by closest hit and only include the first hit for each actor",
             """// Empty and single-hit movement probes need neither a second
    // hit list nor any ordering or duplicate suppression.
    if (hits.empty()) return hits;
    if (hits.end()-hits.begin()==1) {
        auto& hit=*hits.begin();
        tmax -= margin;
        hit.Fraction=(float)(std::max(hit.Fraction-margin,0.0f)/tmax);
        return hits;
    }
    // Sort by closest hit and only include the first hit for each actor""")
    p.write_text(s)


def main(root):
    vita = root / "vita"
    render = root / "src/engine/SurrealEngine/Render"
    tune_sweeps(render.parent / "Collision", root.parent)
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
