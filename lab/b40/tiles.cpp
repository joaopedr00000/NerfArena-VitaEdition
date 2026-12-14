#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#include "hud57.h"
struct Vertex { float x,y,z,u,v,r,g,b,a; };
using BatchVertex=Vertex;
int main() {
    std::vector<Vertex> batchVerts, reference;
    for(int i=0;i<4096;++i) {
        float x0=i*.3f, y0=-i*.7f, x1=x0+(i%33), y1=y0-(i%51);
        float u0=i%7, u1=u0+.25f, v0=i%11, v1=v0-.125f;
        float r=.125f, g=.75f, b=1.f;
        NerfHud57::Geometry<BatchVertex>::Entry* slot=nullptr;
        #include "HostTile.h"
        for(int k : {0,1,3,0,3,2}) {
            reference.push_back({k&1?x1:x0,k&2?y1:y0,0.f,k&1?u1:u0,k&2?v1:v0,r,g,b,1.f});
        }
    }
    assert(reference.size()==batchVerts.size());
    assert(!std::memcmp(reference.data(),batchVerts.data(),reference.size()*sizeof(Vertex)));
    std::puts("4096 HUD quads matched byte for byte");
}
