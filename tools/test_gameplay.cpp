#include "NerfGameplay.h"
#include <cassert>
#include <set>
#include <string>

int main() {
    using namespace NerfGameplay;
    assert(downhill(1200,1,0) && !downhill(1200,0,100));
    assert(!downhill(6100,1,100) && !downhill(1200,1,-100));
    assert(glide(0,.02f,1350)==330 && glide(1349,.02f,1350)==1350);
    assert(approach(-38,803,-2899,4));
    assert(!approach(-38,803,-2899,3) && !approach(-38,803,100,4));
    for(int hz:{20,30,60,120}) {
        const float dt=1.f/hz;
        assert(std::abs(tangentSpeed(600*dt,-800*dt,dt,320,1200)-1000)<.01f);
        assert(tangentSpeed(0,0,dt,550,1200)==550);
        assert(tangentSpeed(1,-2400*dt,dt,320,1200)==1200);
        float vy=320.f;
        for(int k=0;k<hz;++k)vy=glide(vy,dt,1200);
        assert(std::abs(vy-820.f)<.01f);
        float x=-38,vx=0;
        for(int i=0;i<hz*2;++i) {
            vx=steer(x,vx,1.f/hz);
            x+=vx/hz;
        }
        assert(std::abs(x+560)<40);
    }
    std::set<std::string> names;
    for(int i=1;i<=27;++i) assert(*arena(i) && names.insert(arena(i)).second);
    assert(!*arena(-1) && !*arena(0) && !*arena(28));
    for (int i=1;i<=10;++i) {
        assert(touchSlot((i-1)*192,0)==i);
        assert(touchSlot(i*192-1,111)==i);
        assert(reticle(i,0,false,reticles[i])==reticles[i]);
        assert(reticle(i,6,false,reticles[i])==6);
        assert(reticle(i,3,true,reticles[i])==3);
        assert(reticle(i,4,false,-1)==4);
        if (i>1) assert(reticles[i]!=reticles[i-1]);
    }
    assert(!touchSlot(300,112) && !touchSlot(1920,10) && !touchSlot(-1,0));
    assert(reticle(11,3,false,1)==3);
    assert(raiseOffset(0,120)==1.f && raiseOffset(.12f,120)==0.f);
    assert(raiseOffset(.06f,120)==.5f && raiseOffset(0,0)==0.f);
    assert(arrivalSquared(400*400,20)==400.f);
    assert(arrivalSquared(0,20)==225.f);
    for (int hz : {20,25,30,50,60,120}) {
        float speed=0.f;
        for (int i=0;i<hz*2;++i) speed=slideSpeed(speed,500,1.f/hz,1200);
        assert(std::abs(speed-1000.f)<.01f);
        for (int i=0;i<hz;++i) speed=slideSpeed(speed,500,1.f/hz,1200);
        assert(speed==1200.f);
    }
}
