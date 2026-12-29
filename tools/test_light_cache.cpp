// Built against the generated cache, with a counted allocation budget.
#include <string>
#include <cassert>
#define VITA_DATA_ROOT "."
int VitaConfigInt(const char*,int n){return n;}
namespace NerfSessionLog {
    void Write(const char*, const std::string&, bool=false){}
}
namespace NerfCacheBudget {
    int checks=0;
    bool CanAllocate(size_t){++checks;return true;}
}
#include "NerfLightCache.h"
int main() {
    float p[96]{}, s[32]{}, r[32]{};
    auto run = [&](bool stable, bool hit) {
        NerfLightCache::Scope cache(0,32,p,s,r,0,0,0,0,0,1,1,1,1,stable);
        assert(cache.hit==hit);
        if (!hit) r[17]=p[4]+2;
        assert(r[17]==p[4]+2);
        r[0]=0;
    };
    run(false,false);
    assert(!NerfLightCache::calls && !NerfCacheBudget::checks);
    run(true,false);
    assert(NerfLightCache::deferred==1 && !NerfCacheBudget::checks && !NerfLightCache::stores);
    run(true,false);
    r[17]=0;
    run(true,true);
    // Hash collision in an unsampled texel must force an exact refresh.
    p[4]=17;
    run(true,false);
    r[17]=0;
    run(true,true);
    assert(NerfCacheBudget::checks==2 && NerfLightCache::stores==2);
    // Distinct, byte-verified candidates can coexist despite identical samples.
    p[4]=0;run(true,true);
    p[4]=2;run(true,false);
    p[4]=3;run(true,false);
    p[4]=0;run(true,true);
    p[4]=4;run(true,false);
    p[4]=0;run(true,true);
    assert(NerfCacheBudget::checks==4);
    p[4]=17;run(true,false); // least recently used entry was replaced
    s[5]=1;run(true,false);
    s[5]=0;run(true,true);
    assert(NerfCacheBudget::checks==4);
    std::puts("Exact lighting cache, moving lights and in-place refills passed");
}
