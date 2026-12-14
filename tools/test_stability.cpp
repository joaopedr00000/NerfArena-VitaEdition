#include "stability.h"
#include <array>
#include <cassert>
#include <cstdio>

int main() {
    using namespace NerfStability;
    Budget b;
    Refresh r;
    assert(!b.delay(r,1,1,9.0,0));
    assert(!b.delay(r,1,2,3.499,3500));
    assert(b.delay(r,1,2,3.5,3500));
    assert(b.delay(r,1,2,4.0,3500));
    assert(!b.delay(r,1,3,0.2,3500));
    assert(!r.since);
    assert(b.delay(r,1,4,4,3500));
    assert(b.delay(r,1,99,4,3500) && r.since==99);
    assert(!b.delay(r,1,100,4,0));
    // Sustained overload, with the same traversal order on every frame.
    Budget predictive;
    Refresh pending;
    assert(!predictive.delay(pending,1,1,0.49,3500,9000));
    assert(!predictive.delay(pending,1,2,2.5,3500,1000));
    assert(predictive.delay(pending,1,3,2.5,3500,1001));
    assert(predictive.delay(pending,1,3,2.5,3500,0));
    assert(predictive.delay(pending,1,4,2.5,3500,1200));
    assert(predictive.delay(pending,1,5,2.5,3500,1200));
    assert(!predictive.delay(pending,1,6,2.5,3500,1200));
    Budget busy;
    std::array<Refresh,128> maps{};
    std::array<unsigned,128> last{};
    unsigned refreshed=0, peak=0;
    for(unsigned frame=1; frame<=120; ++frame){
        unsigned count=0;
        for(unsigned i=0;i<maps.size();++i){
            const auto id=(std::uint64_t(i)<<32)|1u;
            if (!busy.delay(maps[i],id,frame,6.0,3500)) {
                ++count;
                last[i]=frame;
            } else assert(frame-last[i]<=12);
        }
        refreshed+=count;
        if(count>peak)peak=count;
    }
    assert(refreshed>=128 && peak<32);
    Recovery recovery;
    assert(!recovery.ready(1,false,false));
    recovery.confirmed(true,1);
    assert(!recovery.ready(1,false,false));
    assert(!recovery.ready(2,true,false));
    recovery.confirmed(false,2);
    assert(!recovery.ready(2,false,false));
    assert(!recovery.ready(3,false,true));
    assert(recovery.ready(3,false,false));
    assert(!recovery.ready(4,false,false));
    std::printf("Recovery gates and bounded refresh passed: peak %u of 128 synthetic updates\n",peak);
}
