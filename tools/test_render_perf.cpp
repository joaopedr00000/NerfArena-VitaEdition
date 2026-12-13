#include "render_perf.h"
#include <cassert>
#include <cstdio>
#include <random>
#include <vector>

namespace {
struct Mip { int Width = 32, Height = 64; };
struct Texture {
    std::vector<Mip> UsedMipmaps{Mip{}};
    int FrameCounter = -1;
    bool TextureModified = false;
    int palette = 0;
};
struct Info {
    struct Texture* Texture = nullptr;
    bool bRealtimeChanged = false;
    int palette = 0;
};
struct Renderer {
    int TextureFrameCounter = 0;
    int metadataReads = 0, updates = 0;
    void UpdateTexture(Texture* tex) {
        if (tex && tex->FrameCounter != TextureFrameCounter) {
            tex->FrameCounter = TextureFrameCounter;
            ++updates;
        }
    }
    void UpdateTextureInfo(Info& info, Texture* tex) {
        ++metadataReads;
        info.Texture = tex;
        if (!tex) return;
        info.bRealtimeChanged = tex->TextureModified;
        tex->TextureModified = false;
        if (tex->palette) info.palette = tex->palette;
    }
};

void textureRuns() {
    Texture a, b;
    Renderer render;
    NerfRender::TextureRun<Info> run;
    a.TextureModified = true;
    a.palette = 7;
    for (int i = 0; i < 1000; ++i) {
        run.Prepare(render, &a, true);
        // First triangle was skipped by the device, so bRealtimeChanged
        // was never consumed there. The second must still be clean.
        assert(run.info.bRealtimeChanged == (i == 0));
        assert(run.info.Texture == &a && run.info.palette == 7);
    }
    assert(render.metadataReads == 1 && render.updates == 1);
    a.UsedMipmaps[0].Width = 128;
    a.TextureModified = true;
    run.Prepare(render, &a, true);
    assert(render.metadataReads == 2 && run.info.bRealtimeChanged);
    assert(run.u == 128 * (1.0f / 255.0f));
    run.Prepare(render, &b, true);
    assert(run.info.Texture == &b && !run.info.bRealtimeChanged && run.info.palette == 0);
    ++render.TextureFrameCounter;
    run.Prepare(render, &b, true);
    assert(render.metadataReads == 4 && render.updates == 3);
    run.Prepare(render, &b, false);
    assert(render.metadataReads == 5 && render.updates == 3);
    b.UsedMipmaps.clear();
    b.TextureModified = true;
    run.Prepare(render, &b, true);
    assert(run.u == 256 * (1.0f / 255.0f));
    run.Prepare(render, static_cast<Texture*>(nullptr), true);
    assert(!run.info.Texture && run.v == 256 * (1.0f / 255.0f));
}

void batchHints() {
    std::mt19937 random(39);
    std::vector<unsigned> list;
    std::size_t hints[32]{};
    std::size_t count = 0;
    for (unsigned i = 0; i < 30000; ++i) {
        if (i % 163 == 0) count = 0; // reuse vector storage in another order
        const unsigned key = random() % 128; // 32 textures, four variants each
        const auto match = [key](unsigned batch) { return batch == key; };
        const auto index = NerfRender::FindBatch(list, count, &hints[key / 4], match);
        std::size_t expected = 0;
        while (expected != count && list[expected] != key) ++expected;
        assert(index == expected);
        assert(NerfRender::FindBatch(list, count, nullptr, match) == expected);
        if (index == count) {
            if (list.size() == count) list.emplace_back();
            list[count++] = key;
        }
    }
}

void vertexBytes() {
    struct Vertex { float body[12], uv[2]; };
    std::vector<Vertex> packed, original;
    Vertex tri[3]{};
    for (int i = 0; i < 2000; ++i) {
        for (int k = 0; k < 3; ++k) {
            for (int j = 0; j < 12; ++j) tri[k].body[j] = float(i + k - j);
            tri[k].uv[0] = (i % 256) * (128.0f * (1.0f / 255.0f));
            tri[k].uv[1] = k * (64.0f * (1.0f / 255.0f));
        }
        const float um = 1.0f / (0.75f * 128), vm = 1.0f / (1.5f * 64);
        NerfRender::AppendTriangle(packed, tri, um, vm);
        for (auto v : tri) {
            v.uv[0] *= um;
            v.uv[1] *= vm;
            original.push_back(v);
        }
    }
    assert(original.size() == packed.size());
    assert(std::memcmp(original.data(), packed.data(), packed.size() * sizeof(Vertex)) == 0);
}
} // namespace

int main() {
    textureRuns();
    batchHints();
    vertexBytes();
    std::puts("Renderer parity OK: texture runs, 30000 batch lookups, 6000 packed vertices");
}
