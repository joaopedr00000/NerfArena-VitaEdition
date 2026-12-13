#pragma once

#include <algorithm>
#include <array>
#include <cstdint>

#ifdef __vita__
#include "VitaConfig.h"
#endif

namespace NerfCollision {

#ifdef __vita__
inline bool Compact()
{
    static const bool enabled = VitaConfigInt("collision_compact", 1) != 0;
    return enabled;
}
#endif

// One BSP traversal has one actor. Its caller sorts by Fraction, then
// discards all but the first hit per actor. Compare the stored float,
// not the pre-conversion double, to keep the same node and normal on ties.
template<class Hits, class Hit>
inline void Append(Hits& hits, const Hit& hit, bool compact)
{
    if (!compact || !hit.Actor || hits.empty())
        hits.push_back(hit);
    else if (hit.Fraction < hits.front().Fraction)
        hits.front() = hit;
}

// The collision grid's query stamp already visits each actor once.
// World/actor overlaps still require a stable order; avoid the temporary
// allocation in stable_sort for short lists, preserving equal-key order.
template<class Iterator, class Less>
inline void StableOrder(Iterator begin, Iterator end, Less less)
{
    if (end - begin > 16) {
        std::stable_sort(begin, end, less);
        return;
    }
    for (auto i = begin; i != end; ++i) {
        auto item = *i;
        auto pos = i;
        while (pos != begin && less(item, *(pos - 1))) {
            *pos = *(pos - 1);
            --pos;
        }
        if (pos != i) *pos = item;
    }
}

// Membership only. Never iterate the table to determine route order.
// The outer walking scan owns these 8 KiB on Vita. A nested or oversized
// scan still has the original vector and can use the sorted fallback.
class IncomingHash {
    std::array<std::uintptr_t, 2048> slots{};
    static unsigned Index(std::uintptr_t key)
    {
        return (std::uint32_t(key) * 2654435761u) >> 21;
    }
public:
    template<class Points>
    bool Build(const Points& points)
    {
        slots.fill(0);
        unsigned used = 0;
        for (auto* point : points) {
            if (!point) return false;
            auto key = reinterpret_cast<std::uintptr_t>(point);
            unsigned i = Index(key);
            while (slots[i] && slots[i] != key)
                i = (i + 1) & 2047u;
            if (!slots[i]) {
                if (++used > 1536) return false;
                slots[i] = key;
            }
        }
        return true;
    }

    bool Contains(const void* point) const
    {
        auto key = reinterpret_cast<std::uintptr_t>(point);
        unsigned i = Index(key);
        while (slots[i]) {
            if (slots[i] == key) return true;
            i = (i + 1) & 2047u;
        }
        return false;
    }
};

} // namespace NerfCollision
