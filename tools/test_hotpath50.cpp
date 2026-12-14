#include "matrix_cache50.h"
#include "tick_breakdown50.h"
#include <cassert>
#include <limits>
#include <cstdio>
int main(){
    using namespace NerfMatrix50;
    Cache<4> c;
    float out[16];unsigned builds=0;
    auto get=[&](float f,unsigned flags){
        c.get({Bits(f),Bits(544.f),Bits(960.f),flags},out,[&](float* dst){
            ++builds;for(int i=0;i<16;++i)dst[i]=f+float(i)+flags;
        });
        for(int i=0;i<16;++i)assert(out[i]==f+float(i)+flags);
    };
    for(int i=0;i<1000;++i){get(90.f,0);get(90.f,1);get(75.f,0);}
    assert(builds==3&&c.hits==2997);
    get(0.f,0);get(-0.f,0);assert(builds==5);
    get(90.f,0);assert(builds==6);
    using namespace NerfTick50;
    unsigned runs=0;std::uint64_t now=0;
    auto clock=[&](){return now;};
    auto run=[&](){++runs;now+=12;};
    Measure(Physics,clock,run);assert(runs==1&&stages[Physics].calls==0);
    Begin();Measure(Physics,clock,run);Measure(Physics,clock,run);
    Measure(ScriptTick,clock,run);End();
    assert(stages[Physics].us==24&&stages[Physics].max==12&&stages[Physics].calls==2);
    assert(stages[ScriptTick].calls==1&&runs==4);
    Begin();assert(stages[Physics].calls==0);End();
    std::puts("Exact matrix keys, replacement, sampling gates and timing passed");
}
