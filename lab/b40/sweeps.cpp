// Exercise numeric bevel caches in parallel, including models whose
// geometry changes at the same address between successive sweeps.
#include "Precomp.h"
#include "Collision/BottomLevel/TraceAABBModel.h"
#include <cassert>
#include <cstring>
#include <random>
#include <thread>

void Exception::Throw(const std::string& message) { throw std::runtime_error(message); }

static void compare(bool worker) {
    UModel model;
    UActor owner;
    model.Nodes.resize(5);
    model.Nodes[0].CollisionBound = 0;
    model.LeafHulls = {1, 2, 3, 4, -1};
    for (float f : {-12.f, -12.f, -12.f, 12.f, 12.f, 12.f}) {
        int32_t bits;
        std::memcpy(&bits, &f, sizeof(bits));
        model.LeafHulls.push_back(bits);
    }
    for (int i = 1; i <= 4; ++i) {
        auto& node = model.Nodes[i];
        node.PlaneX = i & 1 ? 0.6f : -0.6f;
        node.PlaneY = i <= 2 ? 0.8f : -0.8f;
        node.PlaneZ = 0;
        node.PlaneW = 7;
    }
    std::mt19937 rng(worker ? 932 : 2355);
    std::uniform_real_distribution<float> coord(-16,16);
    unsigned hits = 0;
    for (int i = 0; i < 10000; ++i) {
        if (i % 13 == 0) model.Nodes[1].PlaneW = 4 + (i % 5);
        const dvec3 origin(-24,coord(rng),coord(rng));
        const dvec3 direction = normalize(dvec3(24,coord(rng),coord(rng)));
        auto sweep = [&](bool cached) {
            TraceAABBModel trace(true,worker,cached);
            return trace.Trace(&owner,&model,origin,0,direction,48,dvec3(1.5),false);
        };
        auto reference = sweep(false);
        auto actual = sweep(true);
        assert(reference.empty() == actual.empty());
        if (actual.empty()) continue;
        assert(actual.front().Fraction == reference.front().Fraction);
        assert(actual.front().Node == reference.front().Node);
        assert(actual.front().Normal == reference.front().Normal);
        ++hits;
    }
    assert(hits > 100 && hits < 10000);
}
int main() {
    std::thread background(compare, true);
    compare(false);
    background.join();
    std::puts("20000 concurrent sweep comparisons passed");
}
