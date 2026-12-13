"""Reduce CPU work in the two classic mesh paths and indexed world rendering."""
from pathlib import Path
import shutil
import sys


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise RuntimeError(f"Unexpected render anchor count for {old[:90]!r}")
    return text.replace(old, new)


def patch_mesh(text):
    text = replace(text, '#include "VisibleMesh.h"',
                   '#include "VisibleMesh.h"\n#include "NerfRenderPerf.h"')
    # Defer cache construction for GPU-only geometry. CPU prepass workers
    # always see a populated buffer. A mixed mesh initializes it once.
    text = replace(text, '    cache.clear();cache.resize(count);', '''    static const bool renderFast = VitaConfigInt("render_fast", 1) != 0;
    cache.clear();
    if (!renderFast || !gpuClassic) cache.resize(count);
    NerfRender::TextureRun<TextureInfo> textureRun;''', 2)
    text = replace(text, '            frame->Device->NerfGpuEnd();',
                   '''            frame->Device->NerfGpuEnd();
            if (cache.empty() && count) cache.resize(count);''', 2)
    for texture in ("tex", "texinfo.Texture"):
        old = f'''\t\tengine->render->UpdateTexture(tex);

\t\tTextureInfo texinfo;
\t\tengine->render->UpdateTextureInfo(texinfo, tex);

\t\tfloat uscale = ({texture} ? {texture}->UsedMipmaps.front().Width : 256) * (1.0f / 255.0f);
\t\tfloat vscale = ({texture} ? {texture}->UsedMipmaps.front().Height : 256) * (1.0f / 255.0f);

        if(gpuClassic)'''
        text = replace(text, old, '''        textureRun.Prepare(*engine->render, tex, renderFast);
        TextureInfo& texinfo = textureRun.info;
        const float uscale = textureRun.u, vscale = textureRun.v;

        if(gpuClassic)''')
    return text


def patch_device(text):
    text = replace(text, '#include "VitaRenderDevice.h"',
                   '#include "VitaRenderDevice.h"\n#include "NerfRenderPerf.h"')
    text = replace(text, 'void VitaRenderDevice::LoadSettings()\n{',
                   '''void VitaRenderDevice::LoadSettings()
{
    settings.renderFast = VitaConfigInt("render_fast", 1) != 0;''')
    text = replace(text, '''\tfor (size_t i = 0; i < count; i++)
\t{
\t\tif (same(list[i]))
\t\t{
\t\t\tif (&list == &textureIndexBatches)
\t\t\t\tlastTextureIndexBatch = i;
\t\t\treturn list[i];
\t\t}
\t}''', '''    size_t* hint = settings.renderFast && texture ? &texture->batchHint : nullptr;
    const size_t index = NerfRender::FindBatch(list, count, hint, same);
    if (index < count)
    {
        if (&list == &textureIndexBatches) lastTextureIndexBatch = index;
        return list[index];
    }''')
    old = '''    float um=GetUMult(info),vm=GetVMult(info);
    for(int i=0;i<3;++i) {
        NerfGpuVertex p=v[i];p.uv[0]*=um;p.uv[1]*=vm;
        nerfVertices.push_back(p);
    }'''
    # NerfGpuTriangle is private to the classic loops. The batch is flushed
    # on texture, material or real-time changes, and at the end of each mesh.
    text = replace(text, old, '''    if (settings.renderFast) {
        if (nerfVertices.empty()) {
            nerfUMult = GetUMult(info);
            nerfVMult = GetVMult(info);
        }
        NerfRender::AppendTriangle(nerfVertices, v, nerfUMult, nerfVMult);
    } else {
        const float um = GetUMult(info), vm = GetVMult(info);
        for (int i = 0; i < 3; ++i) {
            NerfGpuVertex p = v[i];
            p.uv[0] *= um;
            p.uv[1] *= vm;
            nerfVertices.push_back(p);
        }
    }''')
    return text


def apply(root):
    vita = root / "vita"
    mesh = root / "src/engine/SurrealEngine/Render/VisibleMesh.cpp"
    device = vita / "VitaRenderDevice.cpp"
    header = vita / "VitaRenderDevice.h"
    patched_mesh = patch_mesh(mesh.read_text())
    patched_device = patch_device(device.read_text())
    text = replace(header.read_text(), 'struct Settings\n\t{',
                   'struct Settings\n\t{\n\t\tbool renderFast = true;')
    text = replace(text, 'struct TextureEntry\n\t{',
                   'struct TextureEntry\n\t{\n\t\tsize_t batchHint = 0;')
    text = replace(text, '    std::vector<NerfGpuVertex> nerfVertices;',
                   '''    std::vector<NerfGpuVertex, VitaNoInitAlloc<NerfGpuVertex>> nerfVertices;
    float nerfUMult = 0, nerfVMult = 0;''')
    shutil.copyfile(Path(__file__).with_suffix(".h"), vita / "NerfRenderPerf.h")
    header.write_text(text)
    mesh.write_text(patched_mesh)
    device.write_text(patched_device)
    with (vita / "render.cfg").open("a") as cfg:
        cfg.write("render_fast=1\n")
    print("Mesh texture runs, lazy CPU scratch, batched UV reciprocals and validated world batch hints.")


if __name__ == "__main__":
    apply(Path(sys.argv[1]).resolve())
