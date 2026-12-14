// Run the patched physics loop against the original substep order, including
// touches which change the physics mode or delete the actor mid-frame.
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <vector>
enum Modes { PHYS_None, PHYS_Walking, PHYS_Falling, PHYS_Swimming, PHYS_Flying,
    PHYS_Rotating, PHYS_Projectile, PHYS_Rolling, PHYS_Interpolating, PHYS_MovingBrush,
    PHYS_Spider, PHYS_Trailer };
struct Engine { struct { int ue1Version; bool IsKnowWonder(){return false;} } LaunchInfo; } data, *engine=&data;
struct Actor {
    int mode=0, pending=0, action=0;
    bool deleted=false;
    std::vector<float> trace;
    bool coarse=false;
    bool NerfCoarseWalk56(){return coarse;}
    bool bDeleteMe() { return deleted; }
    int Physics() {return mode;}
    int PendingTouch() {return pending;}
    void CheckPendingTouch(){
        if(engine->LaunchInfo.ue1Version<400 || !pending) return;
        trace.push_back(-float(pending--));
        if(action==1) mode=PHYS_Walking;
        if(action==2) deleted=true;
    }
    void TickRotating(float dt) { trace.push_back(dt); }
    void TickWalking(float dt) { trace.push_back(2*dt); if(action==3) mode=PHYS_None; }
    void TickFalling(float){assert(false);}
    void TickSwimming(float){assert(false);}
    void TickFlying(float){assert(false);}
    void TickProjectile(float){assert(false);}
    void TickRolling(float){assert(false);}
    void TickInterpolating(float){assert(false);}
    void TickMovingBrush(float){assert(false);}
    void TickSpider(float){assert(false);}
    void TickTrailer(float){assert(false);}
    void run(float elapsed) {
        bool timerFirst=false;
        #include "HostIdleGate.h"
        {
            substeps(elapsed);
        }
    }
    void substeps(float elapsed) {
        #include "HostTick49.h"
    }
    void reference(float elapsed) {
        for(float t=elapsed;t>0 && !deleted;t-=.02f) {
            float dt=std::min(t,.02f);
            if(mode==PHYS_Walking) { TickWalking(dt); TickRotating(dt); }
            CheckPendingTouch();
        }
    }
};
struct Mesh {
    using NameString=int;
    struct MeshAnimSeq {int Name;};
    std::vector<MeshAnimSeq> AnimSeqs;
    #include "HostSeq49.h"
};
int main(){
    for(int version:{399,400}) for(int m=0;m<=1;++m) for(int n=0;n<6;++n)
    for(int action=0;action<4;++action) for(int ms=0;ms<=200;++ms) {
        engine->LaunchInfo.ue1Version=version;
        Actor a{m,n,action}, b=a;
        a.run(ms*.001f);
        b.reference(ms*.001f);
        assert(a.trace==b.trace && a.mode==b.mode && a.pending==b.pending && a.deleted==b.deleted);
    }
    Actor bot{PHYS_Walking,0,0};bot.coarse=true;bot.substeps(.06f);
    assert(bot.trace.size()==4 && bot.trace[0]==.06f && bot.trace[1]==.03f);
    Mesh mesh;
    assert(!mesh.GetSequence(5));
    for(int i=0;i<200;++i) {
        mesh.AnimSeqs.push_back({i%31});
        for(int name=0;name<34;++name)
            assert(mesh.GetSequence(name)==mesh.AnimSeqs.data()+(name<=i && name<31?name:0));
    }
    puts("19296 physics substeps scenarios and 6800 animation lookups passed");
}
