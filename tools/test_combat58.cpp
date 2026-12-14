#include "combat58.h"
#include <cassert>
#include <cstdio>
int main(){
    using NerfCombat58::Budget;
    for(unsigned count=8;count<=16;++count){
        unsigned first=0,second=0;
        for(unsigned i=0;i<count;++i){if(NerfCombat58::LaneMask(i,count)==1)++first;else ++second;}
        assert(first==count/2&&first+second==count);
    }
    Budget b(16,3500,1000);
    for(unsigned i=0;i<20;++i)assert(b.allow(0,10000));
    assert(!b.allow(1,10000));assert(!b.allow(0,10000));
    Budget c(16,3500,100);
    for(int i=0;i<16;++i)assert(c.allow(1,200));
    assert(!c.allow(1,200));
    Budget d(0,3500,100);
    assert(d.allow(0,4000));assert(!d.allow(1,4000));
    Budget e(0,0,0);
    for(int i=0;i<100;++i)assert(e.allow(2,100000));
    puts("Endpoint budget preserves first reachable seed and unlimited fallback");
}
