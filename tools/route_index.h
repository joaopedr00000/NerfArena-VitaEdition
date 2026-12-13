#pragma once
#include <algorithm>
#include <cstdint>
#include <vector>

namespace NerfRoute {
// Lookup only. Iterating the original list preserves discovery and tie order.
// Slots are 1-based node indices and never retain level objects.
class Index {
    std::vector<std::uint16_t> slots;
    static unsigned hash(const void* p, unsigned mask) {
        const auto key = std::uint32_t(reinterpret_cast<std::uintptr_t>(p));
        const auto h = key * 2654435761u;
        return (h ^ (h >> 16)) & mask;
    }
    template<class Nodes>
    bool insert(const Nodes& nodes, unsigned i) {
        const unsigned mask = unsigned(slots.size() - 1);
        unsigned slot = hash(nodes[i], mask);
        while (slots[slot]) {
            if (nodes[slots[slot] - 1] == nodes[i]) return false;
            slot = (slot + 1) & mask;
        }
        slots[slot] = std::uint16_t(i + 1);
        return true;
    }
public:
    static constexpr unsigned limit = 8192;
    template<class Nodes>
    bool build(const Nodes& nodes) {
        if (nodes.size() > limit) return false;
        unsigned n = 16;
        while (n < 2 * nodes.size()) n *= 2;
        slots.assign(n, 0);
        for (unsigned i = 0; i < nodes.size(); ++i)
            if (!nodes[i] || !insert(nodes, i)) return false;
        return true;
    }
    template<class Nodes>
    unsigned find(const Nodes& nodes, const void* key) const {
        const unsigned mask = unsigned(slots.size() - 1);
        unsigned slot = hash(key, mask);
        while (slots[slot]) {
            const unsigned i = slots[slot] - 1;
            if (nodes[i] == key) return i;
            slot = (slot + 1) & mask;
        }
        return limit;
    }
    void swap(Index& other) { slots.swap(other.slots); }
    std::size_t bytes() const { return slots.capacity() * sizeof(std::uint16_t); }
};
}
