#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace NerfScene {
// Interleave trials so that both paths see similar camera motion. A sky or
// portal traversal is never an independent sample of the main view.
struct WalkPolicy {
    static constexpr unsigned pairs = 12, hold = 360;
    std::array<double,pairs> serial{}, parallel{};
    unsigned step = 0, holdFrames = hold;
    bool chosen = false;
    double serialMedian = 0, parallelMedian = 0;
    bool want() const { return step < 2*pairs ? (step & 1u) != 0 : chosen; }
    bool finish(bool ran, double us) {
        if (step >= 2*pairs) {
            if (chosen && !ran) chosen = false;
            if (++step == 2*pairs + holdFrames) step = 0;
            return false;
        }
        if (ran != want()) {
            chosen = false;
            holdFrames = hold;
            step = 2*pairs;
            return false;
        }
        (ran ? parallel : serial)[step/2] = us;
        if (++step < 2*pairs) return false;
        std::sort(serial.begin(),serial.end());
        std::sort(parallel.begin(),parallel.end());
        serialMedian = (serial[pairs/2-1]+serial[pairs/2])*0.5;
        parallelMedian = (parallel[pairs/2-1]+parallel[pairs/2])*0.5;
        chosen = parallelMedian < serialMedian * 0.88;
        // LAB08 chose serial in all 95 timed trials. Back off only on
        // decisive losses. Map changes still reset the entire policy.
        holdFrames = parallelMedian > serialMedian*1.15 ?
            std::min(holdFrames*2,hold*8) : hold;
        return true;
    }
};

// Aligned, conservative span for finite-radius, local point lights only.
// Each block uses the actual world locations, including skewed/scaled maps.
struct Span { int first, count; };
struct LightBounds {
    static constexpr int block = 128;
    struct Box { float lo[3], hi[3]; };
    std::vector<Box> boxes;
    bool usable = false;
    template<class V>
    void build(const V* points, int n) {
        usable = false;
        boxes.resize((n-1)/block+1);
        for (int first=0; first<n; first+=block) {
            const auto& p=points[first];
            auto& box=boxes[first/block];
            box={{p.x,p.y,p.z},{p.x,p.y,p.z}};
            for (int i=first;i<std::min(first+block,n);++i) {
                const auto& v=points[i];
                const float a[]={v.x,v.y,v.z};
                for(int j=0;j<3;++j) {
                    if(!std::isfinite(a[j])) return;
                    box.lo[j]=std::min(box.lo[j],a[j]);
                    box.hi[j]=std::max(box.hi[j],a[j]);
                }
            }
        }
        usable = true;
    }
    template<class V>
    Span range(const V& light, float radius, int n) const {
        if (!usable || !(radius > 0) || !std::isfinite(radius) ||
            !std::isfinite(light.x) || !std::isfinite(light.y) || !std::isfinite(light.z))
            return {0,n};
        // Leave a margin for the single-precision reciprocal and NEON math.
        const float r=radius*1.001f+0.01f;
        const float x[]={light.x,light.y,light.z};
        auto touches=[&](const Box& box) {
            float distance=0;
            for (int j=0;j<3;++j) {
                const float d=std::max(0.f,std::max(box.lo[j]-x[j],x[j]-box.hi[j]));
                distance+=d*d;
            }
            return distance <= r*r;
        };
        int a=0,b=int(boxes.size());
        while(a<b && !touches(boxes[a])) ++a;
        if(a==b) return {0,0};
        while(b>a+1 && !touches(boxes[b-1])) --b;
        return {a*block,std::min(n,b*block)-a*block};
    }
};
}
