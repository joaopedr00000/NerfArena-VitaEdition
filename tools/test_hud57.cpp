#include "hud57.h"
#include <cassert>
#include <cstdio>
struct Vertex {float x,y,z,u,v,r,g,b,a;};
int main(){
    using namespace NerfHud57;
    assert(Outside(960,0,10,10,960,544));
    assert(Outside(-10,0,10,10,960,544));
    assert(!Outside(-9,0,10,10,960,544));
    assert(!Outside(0,0,-1,10,960,544));
    assert(!Outside(NAN,0,10,10,960,544));
    Geometry<Vertex,2> cache;
    std::array<float,11> k{1,2,3,4,5,6,7,8,9,10,11};
    Vertex q[6]{};q[5].a=1;
    bool hit;
    auto* e=cache.Next(k,hit);assert(e&&!hit);
    cache.Store(e,q);
    assert(cache.Next(k,hit)&&!hit);
    assert(!cache.Next(k,hit));
    cache.Begin();e=cache.Next(k,hit);assert(hit&&SameQuad(e->vertices,q));
    cache.Begin();k[9]=0;e=cache.Next(k,hit);assert(!hit);
    cache.Store(e,q);cache.Begin();k[9]=-0.f;
    assert(cache.Next(k,hit)&&!hit);
    q[0].a=2;assert(!SameQuad(e->vertices,q));
    puts("Exact HUD geometry, signed zero, bounded cache, viewport rejection and duplicate checks passed");
}
