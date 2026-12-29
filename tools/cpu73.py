"""Apply CPU-only changes to a prepared B71 tree."""
import sys
from difflib import unified_diff
from pathlib import Path

tools = Path(__file__).resolve().parent
root = tools.parent / 'work/flipendo'
base = root if '--prepared' in sys.argv else root.parents[2] / 'B71-ajustes/work/flipendo'
engine = 'src/engine/SurrealEngine/'
diff = []

def replace(s, before, after):
    assert s.count(before) == 1, before
    return s.replace(before, after)

def edit(file, func):
    old = (base / file).read_text(encoding='utf8')
    new = func(old)
    assert new != old
    p = root / file
    if p.read_text(encoding='utf8') != new:
        p.write_text(new, encoding='utf8')
    diff.extend(unified_diff(old.splitlines(True), new.splitlines(True), 'a/' + file, 'b/' + file))

edit(engine + 'Utils/UTF8Reader.h', lambda s: replace(s, '\tvoid next();', '''\tvoid next();

    // Consume a codepoint without looking up the UTF-8 length for ASCII.
    // The original reader still defines the handling of multibyte and invalid data.
    unsigned int read()
    {
        if (current_position < length && data[current_position] < 0x80)
            return data[current_position++];
        const unsigned int result = character();
        next();
        return result;
    }'''))

def canvas(s):
    s = replace(s, '#include "RenderSubsystem.h"', '#include "RenderSubsystem.h"\n#include "Utils/UTF8Reader.h"')
    s = replace(s, '\t\tfor (char32_t c : UFont::Codepoints(textBlocks[i]))\n\t\t{',
                '''        const auto& block = textBlocks[i];
        UTF8Reader reader(block.data(), block.size());
        while (!reader.is_end())
        {
            const auto c = reader.read();''')
    before = '\tfor (char32_t c : UFont::Codepoints(text))\n\t{'
    assert s.count(before) == 2
    return s.replace(before, '''    UTF8Reader reader(text.data(), text.size());
    while (!reader.is_end())
    {
        const auto c = reader.read();''')

edit(engine + 'Render/RenderCanvas.cpp', canvas)

def visible(s):
    s = replace(s, 'bool swapFrontAndBack = dot(ViewLocation, plane) < 0.0f;',
                'const float planeDistance = dot(ViewLocation, plane);\n\tbool swapFrontAndBack = planeDistance < 0.0f;')
    s = replace(s, 'ProcessNodeSurface(polynode, swapFrontAndBack);', '''const bool cameraFront = polynode == node
            ? planeDistance >= 0.f
            : dot(ViewLocation, vec4(polynode->PlaneX, polynode->PlaneY, polynode->PlaneZ, -polynode->PlaneW)) >= 0.f;
        ProcessNodeSurface(polynode, swapFrontAndBack, cameraFront);''')
    s = replace(s, 'void VisibleFrame::ProcessNodeSurface(BspNode* node, bool front)', 'void VisibleFrame::ProcessNodeSurface(BspNode* node, bool front, bool cameraFront)')
    return replace(s, '    const bool cameraFront = dot(ViewLocation, vec4(node->PlaneX, node->PlaneY, node->PlaneZ, -node->PlaneW)) >= 0.0f;\n', '')

edit(engine + 'Render/VisibleFrame.cpp', visible)
edit(engine + 'Render/VisibleFrame.h', lambda s: replace(s, 'ProcessNodeSurface(BspNode* node, bool front);', 'ProcessNodeSurface(BspNode* node, bool front, bool cameraFront);'))

for name in ('CMakeLists.txt', 'vita_main.cpp', 'NerfSessionLog.h', 'VitaConfig.h', 'VitaRenderDevice.cpp'):
    edit('vita/' + name, lambda s: s.replace('00.71"', '00.73"').replace('B71', 'B73').replace('B73-UserRequests', 'B73-B71CPU'))

assert (root / 'vita/render.cfg').read_bytes() == (base / 'vita/render.cfg').read_bytes()
(tools / 'cpu73.patch').write_text(''.join(diff), encoding='utf8')
