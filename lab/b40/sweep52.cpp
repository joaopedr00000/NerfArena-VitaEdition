#include "Precomp.h"
#include "Packages/Engine/Resources/Level/UModel.h"
#include "sweep52.h"
#include <cassert>
#include <cstdio>
#include <random>
void Exception::Throw(const std::string& message) { throw std::runtime_error(message); }

int main() {
    using namespace NerfSweep52;
    UActor actor,other;
    UModel model;
    model.Nodes.resize(3);
    Cache cache;
    cache.entries.resize(4); // force collisions
    vec3 a{1,2,3},b{44,2,3};
    auto k=MakeKey(1,5,0,a,b,20,16,false);
    bool hit;
    auto* candidate=cache.probe(k,hit);
    assert(!hit && candidate);
    CollisionHitList raw;
    save(*candidate,k,model,&actor,raw);
    assert(cache.probe(k,hit)==candidate && hit);
    assert(restore(*candidate,model,&actor,raw) && raw.empty());
    raw.push_back({1.25f,{0,0,1},&actor,&model.Nodes[2],&model.Nodes[2]});
    save(*candidate,k,model,&actor,raw);
    model.Nodes.reserve(1024);
    CollisionHitList reconstructed;
    assert(restore(*candidate,model,&other,reconstructed));
    auto& h=reconstructed.front();
    assert(h.Fraction==1.25f && h.Normal.z==1 && h.Actor==&other &&
           h.Node==model.Nodes.data()+2 && h.NodeHead==h.Node);
    model.Nodes.resize(1);
    assert(!restore(*candidate,model,&other,reconstructed));
    for(int i=0;i<12;++i) {
        auto changed=k;
        if(i<8) changed.bits[i]^=1;
        if(i==8)++changed.serial;
        if(i==9)++changed.epoch;
        if(i==10)++changed.scope;
        if(i==11)++changed.mask;
        cache.probe(changed,hit);
        assert(!hit);
    }
    CollisionHitList empty;
    for(unsigned i=1;i<=10000;++i) {
        auto updated=k;updated.serial=i+1;
        candidate=cache.probe(updated,hit);
        assert(!hit);
        save(*candidate,updated,model,&actor,empty);
        assert(cache.probe(updated,hit)==candidate && hit);
    }
    cache.probe(k,hit);
    assert(!hit);
    Retry<int> gate;
    int wall1,wall2;
    assert(!gate.stop(&wall1,true) && !gate.stop(&wall2,true));
    assert(!gate.stop(&wall2,false) && !gate.stop(&wall2,true));
    assert(gate.stop(&wall2,true));
    assert(!gate.stop(nullptr,true) && !gate.stop(&wall2,true));

    // B55 uses the blocking actor as the key, scoped to one substep.
    for (unsigned mask=0;mask<32;++mask) {
        Retry<UActor> blocked;
        bool prior=false;
        for (unsigned i=0;i<5;++i) {
            bool stationary=(mask & (1u<<i))!=0;
            assert(blocked.stop(&actor,stationary)==(stationary && prior));
            prior=stationary;
        }
        assert(!blocked.stop(&other,true));
        assert(!blocked.stop(nullptr,true));
        assert(!blocked.stop(&other,true));
        assert(blocked.stop(&other,true));
    }

    std::mt19937 rng(52);
    std::uniform_real_distribution<float> coord(-2500,2500), unit(0,1);
    for(int i=0;i<50000;++i) {
        vec3 from{coord(rng),coord(rng),coord(rng)},to{coord(rng),coord(rng),coord(rng)};
        if(i%2==0){to.x=from.x;to.y=from.y;}
        float r=unit(rng)*70,hgt=unit(rng)*100,ar=unit(rng)*50,ah=unit(rng)*60;
        Bounds<vec3> bounds(from,to,hgt,r);
        auto dir=to-from;
        auto p=from+dir*unit(rng);
        if(i%3==0 && length(dir)>0)p=to+normalize(dir);
        p.x+=r+ar;p.z-=hgt+ah;
        assert(!bounds.outside(p,ah,ar));
        p.x=std::max(from.x,to.x)+r+ar+4;
        assert(bounds.outside(p,ah,ar));
    }
    std::puts("B52 exact keys, epoch, owner rebinding, 10000 evictions, wall retries and 50000 bounds checks passed");
}
