#pragma once
#include <cstddef>
#include <cstring>
#include <type_traits>

namespace NerfRender {

// Local to one synchronous mesh pass. No UObject or mip pointer survives it.
// UpdateTextureInfo consumes TextureModified even for an invisible triangle.
template<class Info>
struct TextureRun {
    Info info{};
    float u = 0, v = 0;

    template<class Renderer, class Texture>
    void Prepare(Renderer& renderer, Texture* tex, bool fast) {
        if (fast && tex && info.Texture == tex && tex->FrameCounter == renderer.TextureFrameCounter &&
            !tex->TextureModified) {
            info.bRealtimeChanged = false;
            return;
        }
        renderer.UpdateTexture(tex);
        info = Info{};
        renderer.UpdateTextureInfo(info, tex);
        if (!tex || tex->UsedMipmaps.empty()) {
            u = v = 256.0f * (1.0f / 255.0f);
            return;
        }
        const auto& mip = tex->UsedMipmaps.front();
        u = mip.Width * (1.0f / 255.0f);
        v = mip.Height * (1.0f / 255.0f);
    }
};

// An index survives vector reallocation, but may point at another material
// after a flush. Check the complete batch key before accepting any hit.
template<class Batches, class Match>
inline std::size_t FindBatch(const Batches& list, std::size_t count,
                             std::size_t* hint, Match same) {
    if (hint && *hint < count && same(list[*hint])) return *hint;
    std::size_t i = 0;
    while (i < count && !same(list[i])) ++i;
    if (hint) *hint = i;
    return i;
}

// The destination uses VitaNoInitAlloc. Write all three vertices before use.
// Keep the UV operations separate so the original rounding order is preserved.
template<class Buffer, class Vertex>
inline void AppendTriangle(Buffer& out, const Vertex* triangle, float um, float vm) {
    static_assert(std::is_same_v<typename Buffer::value_type, Vertex>);
    static_assert(std::is_trivially_copyable_v<Vertex>);
    const std::size_t first = out.size();
    out.resize(first + 3);
    auto* dst = out.data() + first;
    std::memcpy(dst, triangle, 3 * sizeof(Vertex));
    for (int i = 0; i < 3; ++i) {
        dst[i].uv[0] *= um;
        dst[i].uv[1] *= vm;
    }
}

} // namespace NerfRender
