// Exercise the generated floor decision and dispatch gate with a deterministic
// collision provider. No stand-in for actual Vita movement or scene tests.
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <vector>
struct vec3 {float z;};
struct CollisionHit {float Fraction; vec3 Normal; int Actor;};
namespace NerfFrameMetrics {unsigned groundReuses=0;}
int VitaConfigInt(const char*, int) {return std::atoi(std::getenv("GROUND_TEST"));}
struct UActor {
    CollisionHit fixture;
    int kind, queries=0;
    std::vector<int> events;
    bool bStatic(){return kind==1;}
    bool bMovable(){return kind!=2;}
    bool Brush(){return kind==3;}
    void SetBase(int actor,bool notify){assert(notify);events.push_back(actor);}
    CollisionHit TryMoveChecked(vec3, bool dryRun, bool ownBase, bool* groundAccepted) {
        assert(ownBase);
        ++queries;
        auto blockingHit=fixture;
        #include "HostFloorGate.h"
        events.push_back(-1);
        return blockingHit;
    }
    CollisionHit TryMove(vec3 delta, bool dry=false) {
        return TryMoveChecked(delta,dry,true,nullptr);
    }
    bool TryStepToGround(vec3 delta);
};
#include "HostGround.h"

int main() {
    const bool enabled=VitaConfigInt("",0);
    unsigned expectedReuses=0;
    for (int kind=0;kind<4;++kind)
    for (float f:{0.f,0.001f,0.5f,0.99999f,1.f})
    for (float z:{-1.f,0.f,0.70709f,0.7071f,0.70711f,1.f}) {
        UActor a{{f,{z},42},kind};
        const bool floor=f!=1.f && z>=0.7071f;
        assert(a.TryStepToGround({-5.f})==floor);
        const bool reused=floor && enabled && kind==0;
        expectedReuses+=reused;
        assert(a.queries==1+int(floor && !reused));
        assert(a.events==(floor ? std::vector<int>{-1,42} : std::vector<int>{}));
    }
    assert(NerfFrameMetrics::groundReuses==expectedReuses);
    std::printf("120 floor gate scenarios, %u repeated traces avoided\n",expectedReuses);
}
