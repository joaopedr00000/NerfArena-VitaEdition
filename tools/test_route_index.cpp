#include "route_index.h"
#include <cassert>
#include <cstdio>
#include <random>
#include <numeric>

int main() {
    NerfRoute::Index ids, spare;
    std::vector<int> entries(NerfRoute::Index::limit+1);
    std::vector<int*> nodes;
    std::mt19937 rng(42);
    for(unsigned n : {0, 1, 8, 9, 95, 300, 1000, 8192, 91}) {
        nodes.clear();
        for (unsigned i=0;i<n;++i) nodes.push_back(&entries[i]);
        std::shuffle(nodes.begin(),nodes.end(),rng);
        assert(ids.build(nodes));
        for(unsigned i=0;i<n;++i) assert(ids.find(nodes,nodes[i])==i);
        assert(ids.find(nodes,&entries[n])==ids.limit);
        ids.swap(spare);
        assert(ids.build(nodes));
        ids.swap(spare);
    }
    nodes.push_back(nodes[0]);
    assert(!ids.build(nodes));
    nodes.back()=nullptr;
    assert(!ids.build(nodes));
    nodes.resize(ids.limit+1);
    assert(!ids.build(nodes));
    std::puts("Route IDs preserve all 8192 slots, reordering, misses and nested workspaces");
}
