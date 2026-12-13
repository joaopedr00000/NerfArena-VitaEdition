#pragma once
#include <atomic>
#include <cstdint>
namespace NerfLab08 {
inline constexpr int Count=8, Warm=20, Measure=90, Cap=1140;
inline constexpr const char* Names[Count]={"B43_CONTROL_A","MESH_SERIAL","MESH_MIN128","MESH_MIN768","CLIP_ROW_OFF","NAV_DIRECT256","LIGHT_FINE","B43_CONTROL_B"};
inline std::atomic<int> profile{0};
inline uint64_t boot=0;
inline int Current(){return profile.load(std::memory_order_relaxed);}
inline bool Mesh(bool baseline){return baseline && Current()!=1;}
inline unsigned MeshMin(unsigned baseline){return Current()==2?128u:Current()==3?768u:baseline;}
inline bool Clip(bool baseline){return baseline && Current()!=4;}
inline bool NavDirect(){return Current()==5;}
inline int Light(int baseline){return Current()==6?512:baseline;}
inline int Accumulate(int baseline){return Current()==6?2048:baseline;}
static_assert(Count*(Warm+Measure)<Cap && Warm<=60 && Cap<1200);
}
