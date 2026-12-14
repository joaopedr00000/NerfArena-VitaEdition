#pragma once
#include <array>
#include <cstdint>
namespace NerfTick50 {
enum Phase { Animation, ScriptTick, State, Physics, Timer, Count };
struct Sample { std::uint64_t us=0,calls=0,max=0; };
inline std::array<Sample,Count> stages{};
inline bool active=false;
inline void Begin(){stages={};active=true;}
inline void End(){active=false;}
template<class Clock,class Run>
inline void Measure(Phase stage,Clock clock,Run run) {
    if(!active){run();return;}
    const auto t=clock();run();const auto elapsed=clock()-t;
    auto& s=stages[stage];s.us+=elapsed;++s.calls;
    if(elapsed>s.max)s.max=elapsed;
}
}
