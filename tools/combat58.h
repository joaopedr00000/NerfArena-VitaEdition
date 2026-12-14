#pragma once
#include <cstdint>
namespace NerfCombat58 {
inline constexpr unsigned LaneMask(unsigned index,unsigned count){return index<count/2?1u:2u;}
struct Budget {
    unsigned attempts=0,limit;
    uint64_t begin,limitUs;
    bool stopped=false;
    Budget(unsigned n,uint64_t us,uint64_t now):limit(n),begin(now),limitUs(us){}
    // Never reject the first successful endpoint. Once an endpoint
    // exists, leave remaining flags clear in the original scan order.
    bool allow(unsigned seeds,uint64_t now) {
        if(stopped)return false;
        if(seeds && ((limit && attempts>=limit) ||
           (limitUs && now>=begin && now-begin>=limitUs))) {
            stopped=true;return false;
        }
        ++attempts;return true;
    }
};
struct Stats { unsigned scans=0,attempts=0,limited=0,asyncBatches=0,asyncJobs=0; uint64_t joinUs=0; };
inline Stats stats;
}
