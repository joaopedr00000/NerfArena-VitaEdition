#pragma once
#include <cstdint>
namespace NerfStability {
// No owned pointers and no queued actor lists. The next visible request
// recomputes its inputs. Prioritize one oldest outstanding map each frame.
struct Refresh {
    std::uint64_t since=0;
    std::uint64_t skippedAt=0;
};
struct Budget {
    std::uint64_t frame=0, priority=0, next=0, oldest=0;
    bool extraUsed=false;
    bool delay(Refresh& r,std::uint64_t id,std::uint64_t now,
               double spentMs,int limitUs,unsigned predictedUs=0) {
        if (now!=frame) {
            priority=now==frame+1 ? next : 0;
            next=oldest=0;
            extraUsed=false;
            frame=now;
        }
        if (!limitUs || !now) { r={}; return false; }
        if (r.skippedAt==now) return true;
        if (r.skippedAt+1!=now) r={};
        // Allow progress at the start of a frame even after an unusually costly build.
        const double spentUs=spentMs*1000.0;
        if (spentUs < limitUs && (spentUs<500 || spentUs+predictedUs<=limitUs)) { r={}; return false; }
        if (!r.since) r.since=now;
        // Stagger deadlines over map IDs. Never starve a continuously
        // visible lightmap, even if every frame spends its budget early.
        if (now-r.since >= 6+(((id>>32)%7+7-(r.since+6)%7)%7)) { r={}; return false; }
        if (!extraUsed && id==priority && now-r.since>=3) {
            extraUsed=true;
            r={};
            return false;
        }
        r.skippedAt=now;
        if (!oldest || r.since<oldest) { oldest=r.since; next=id; }
        return true;
    }
};
struct Recovery {
    int epoch=0;
    bool shader=false,queue=false,attempted=false;
    void confirmed(bool gpu,int current) {
        if(attempted) return;
        epoch=current;
        if(gpu) shader=true; else queue=true;
    }
    bool ready(int current,bool pending,bool failed) {
        if (attempted || pending || failed || current==epoch || (!shader && !queue)) return false;
        attempted=true;
        return true;
    }
};
}
