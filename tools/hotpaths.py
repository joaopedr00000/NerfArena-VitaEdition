"""B42: exact occlusion row summaries and lower-cost HUD hot paths."""
from pathlib import Path
import sys
from cortex_a9 import once

def patch_clip(path):
    s=path.read_text()
    s=once(s,'#include <vector>','#include <vector>\n#include <algorithm>\n#ifdef __vita__\n#include "VitaConfig.h"\n#endif')
    s=once(s,'std::vector<uint32_t> bits;', '''std::vector<uint32_t> bits;
    // One bit per word: set iff that word contains an uncovered pixel.
    std::vector<uint32_t> rowOpen;
    bool fastRows = true;''')
    s=once(s,'openLine.assign(words, 0u);','''openLine.assign(words, 0u);
        rowOpen.assign(h, 0xffffffffu);''')
    s=once(s,'void Clear()\n\t{','''void Clear()
    {
#ifdef __vita__
        static const bool enabled=VitaConfigInt("clip_row_summary",1)!=0;
        fastRows=enabled;
#endif
        if (words<=32) {
            const int openWords=(width+31)/32;
            const uint32_t mask=openWords==32 ? 0xffffffffu : ((1u<<openWords)-1u);
            std::fill(rowOpen.begin(),rowOpen.end(),mask);
        }''')
    # Keep the original bitset as the sole authority. Summary maintained even
    # in baseline mode, allowing a deterministic reference comparison.
    s=once(s,'line[w0] |= m;\n\t\t\treturn open != 0;', '''line[w0] |= m;
            if (words<=32 && line[w0]==0xffffffffu) rowOpen[y] &= ~(1u<<w0);
            return open != 0;''')
    s=once(s,'line[w1] |= m;\n\t\treturn open != 0;', '''line[w1] |= m;
        if (words<=32) {
            uint32_t covered=Mask(w0+1,w1);
            if (line[w0]==0xffffffffu) covered |= 1u<<w0;
            if (line[w1]==0xffffffffu) covered |= 1u<<w1;
            rowOpen[y] &= ~covered;
        }
        return open != 0;''')
    # Original IsVisible remains the single-row reference and small-span path.
    s=once(s,'if (a==b) {\n            const uint32_t mask=left&right;', '''if (fastRows && words<=32 && a!=b) {
            const uint32_t middle=Mask(a+1,b);
            const uint32_t edges=(1u<<a)|(1u<<b);
            for (int y=top;y<bottom;++y) {
                const uint32_t open=rowOpen[y];
                if (open&middle) return true;
                if (!(open&edges)) continue;
                const auto* line=bits.data()+size_t(y)*words;
                if ((~line[a]&left) || (~line[b]&right)) return true;
            }
            return false;
        }
        if (a==b) {
            const uint32_t mask=left&right;''')
    path.write_text(s)

def main(root):
    vita=root/"vita"
    engine=root/"src/engine/SurrealEngine"
    patch_clip(vita/"VitaClipBits.h")
    # Font-owned, bounded caches retain the B41 invalidation rules.
    font=engine/"Packages/Engine/Resources/UFont.h"
    s=once(font.read_text(),"nerfTextSizes[32]","nerfTextSizes[128]")
    if s.count("std::hash<std::string>{}(text)&31")!=2:
        raise RuntimeError("unexpected font cache layout")
    font.write_text(s.replace("std::hash<std::string>{}(text)&31","std::hash<std::string>{}(text)&127"))
    canvas=engine/"Render/RenderCanvas.cpp"
    s=once(canvas.read_text(),"static Words wordsCache[32];","static Words wordsCache[128];")
    s=once(s,"wordsCache[std::hash<std::string>{}(text)&31]","wordsCache[std::hash<std::string>{}(text)&127]")
    canvas.write_text(s)
    # Reuse exact UV reciprocals within a texture-size run, not texture
    # pointers. Invalid/zero denominators always follow original division.
    device=vita/"VitaRenderDevice.cpp"
    s=device.read_text()
    start=s.index("void VitaRenderDevice::DrawTile(")
    end=s.index("void VitaRenderDevice::DrawComplexSurface(",start)
    body=s[start:end]
    body=once(body,'''float umult = 1.0f / (Info.UScale * Info.USize);
\tfloat vmult = 1.0f / (Info.VScale * Info.VSize);''','''const float du=Info.UScale * Info.USize, dv=Info.VScale * Info.VSize;
    static const bool fast=VitaConfigInt("hud_uv_cache",1)!=0;
    static float lastU=0.0f,lastV=0.0f,invU=0.0f,invV=0.0f;
    float umult,vmult;
    if (fast && du>0.0f && dv>0.0f) {
        if (du!=lastU) { lastU=du; invU=1.0f/du; }
        if (dv!=lastV) { lastV=dv; invV=1.0f/dv; }
        umult=invU; vmult=invV;
    } else {
        umult=1.0f/du; vmult=1.0f/dv;
    }''')
    device.write_text(s[:start]+body+s[end:])
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        path=vita/name
        s=path.read_text()
        if "B41" not in s: raise RuntimeError("Missing B41 identity in "+name)
        path.write_text(s.replace("B41-Scene","B42-Hotpaths").replace("B41","B42"))
    path=vita/"CMakeLists.txt"
    path.write_text(once(path.read_text(),'"00.41"','"00.42"'))
    with (vita/"render.cfg").open("a") as f:
        f.write("\nclip_row_summary=1\nhud_uv_cache=1\n")
    print("B42: exact occlusion word summaries; bounded larger font caches; exact HUD UV reciprocal reuse.")

if __name__=="__main__":
    main(Path(sys.argv[1]))
