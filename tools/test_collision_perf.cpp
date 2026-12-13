#include "collision_perf.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <random>
#include <vector>

namespace {
struct Hit {
    float Fraction;
    int* Actor;
    unsigned node;
};
using Hits = std::vector<Hit>;

Hits finalize(Hits hits, bool fast)
{
    auto less = [](const Hit& a, const Hit& b) { return a.Fraction < b.Fraction; };
    if (fast) NerfCollision::StableOrder(hits.begin(), hits.end(), less);
    else std::stable_sort(hits.begin(), hits.end(), less);
    Hits unique;
    for (const auto& h : hits) {
        auto same = [&](const Hit& first) { return first.Actor == h.Actor; };
        if (!h.Actor || std::none_of(unique.begin(), unique.end(), same))
            unique.push_back(h);
    }
    return unique;
}

void test_hits()
{
    std::mt19937 rng(2026);
    int actors[16]{};
    for (unsigned trial = 0; trial < 2000; ++trial) {
        Hits all, compact;
        unsigned node = 0;
        // Non-adjacent groups may refer to the same owner. Null owners
        // stay distinct. Short lists exercise the stable insertion sort.
        for (unsigned i = 0; i < trial % 24; ++i) {
            int* owner = i % 11 ? &actors[rng() % 16] : nullptr;
            Hits group, reference;
            unsigned count = rng() % 25;
            for (unsigned j = 0; j < count; ++j) {
                Hit h{float(rng() % 6), owner, ++node};
                NerfCollision::Append(reference, h, false);
                NerfCollision::Append(group, h, true);
            }
            assert(reference.size() == count);
            assert(group.size() == (owner && count ? 1 : count));
            all.insert(all.end(), reference.begin(), reference.end());
            compact.insert(compact.end(), group.begin(), group.end());
        }
        auto expected = finalize(all, false);
        auto got = finalize(compact, true);
        assert(got.size() == expected.size());
        for (std::size_t i = 0; i < got.size(); ++i)
            assert(got[i].node == expected[i].node);
    }
    // The nearer double may round to the exact same stored float.
    Hits ties;
    NerfCollision::Append(ties, Hit{float(std::nextafter(2., 3.)), actors, 1}, true);
    NerfCollision::Append(ties, Hit{2.f, actors, 2}, true);
    assert(ties.size() == 1 && ties.front().node == 1);
}

void test_membership()
{
    NerfCollision::IncomingHash table;
    int points[2048]{};
    std::vector<int*> edges;
    for (unsigned i = 0; i < 1536; ++i) {
        edges.push_back(&points[i]);
        edges.push_back(&points[i / 2]);
    }
    assert(table.Build(edges));
    for (unsigned i = 0; i < 2048; ++i)
        assert(table.Contains(&points[i]) == (i < 1536));
    assert(!table.Contains(nullptr));
    edges.push_back(&points[1536]);
    assert(!table.Build(edges)); // caller takes sorted path
    edges.clear();
    assert(table.Build(edges));
    for (auto& point : points) assert(!table.Contains(&point));
    edges.push_back(&points[1842]);
    assert(table.Build(edges) && table.Contains(&points[1842]));
}
} // namespace

int main()
{
    test_hits();
    test_membership();
    std::puts("Collision: 2000 mixed-owner parity cases, float ties and bounded membership passed");
}
