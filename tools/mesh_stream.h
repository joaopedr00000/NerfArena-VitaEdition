#pragma once
#include <algorithm>
#include <cstddef>
#include <type_traits>

namespace NerfStream {
// Only consecutive opaque faces using exactly the same material can share a
// reservation. Keep short runs on the normal path so they can still coalesce.
template<class Faces, class Matches, class Read, class Device, class Scene, class Info, class Mesh>
inline std::size_t Emit(const Faces& faces, std::size_t first, Matches matches, Read read,
                        Device* device, Scene* frame, Info& info, unsigned flags,
                        const Mesh& mesh, const int* offsets, float us, float vs, bool& available) {
    if (!available || offsets[0] < 0 || offsets[1] < 0 || faces.size() - first < 4) return 0;
    const std::size_t last = std::max(offsets[0], offsets[1]);
    const std::size_t limit = std::min(mesh.Verts.size(), mesh.Normals.size());
    if (last >= limit) return 0;
    const std::size_t maxCount = std::min<std::size_t>(faces.size() - first, 2000);
    std::size_t count = 0;
    for (; count < maxCount; ++count) {
        const auto& face = faces[first + count];
        if (!matches(face)) break;
        int k = 0;
        for (; k < 3; ++k) {
            float u=0, v=0;
            if (read(face, k, u, v) >= limit - last) break;
        }
        if (k != 3) break;
    }
    if (count < 4) return 0;
    float um = 0, vm = 0;
    auto* out = device->NerfGpuReserve(frame, info, flags, unsigned(count), um, vm);
    if (!out) {
        // Serial GL or shader fallback. Do not rescan the tail for every face.
        available = false;
        return 0;
    }
    // The queue owns this exact range through submission. No callbacks or
    // heap operations between reserving it and filling the last vertex.
    using Vertex = std::remove_reference_t<decltype(*out)>;
    static_assert(sizeof(Vertex) == 14 * sizeof(float));
    for (std::size_t i = 0; i < count; ++i) {
        const auto& face = faces[first + i];
        for (int k = 0; k < 3; ++k) {
            float u=0, v=0;
            const std::size_t index = read(face, k, u, v);
            const auto a = index + offsets[0], b = index + offsets[1];
            const auto& p = mesh.Verts[a];
            const auto& q = mesh.Verts[b];
            const auto& n = mesh.Normals[a];
            const auto& m = mesh.Normals[b];
            *out++ = Vertex{{p.x,p.y,p.z}, {q.x,q.y,q.z}, {n.x,n.y,n.z}, {m.x,m.y,m.z},
                            {(u * us) * um, (v * vs) * vm}};
        }
    }
    device->NerfGpuEnd();
    return count;
}

template<class Mesh, class Face>
inline std::size_t LodIndex(const Mesh& mesh, int base, const Face& face, int k, float& u, float& v) {
    const std::size_t wi = face.Indices[k];
    if (wi >= mesh.Wedges.size() || base < 0) return std::size_t(-1);
    const auto& wedge = mesh.Wedges[wi];
    const std::size_t i = std::size_t(wedge.Vertex) + base;
    u = wedge.U;
    v = wedge.V;
    if (mesh.ReMapAnimVerts.empty()) return i;
    return i < mesh.ReMapAnimVerts.size() ? std::size_t(mesh.ReMapAnimVerts[i]) : std::size_t(-1);
}
}
