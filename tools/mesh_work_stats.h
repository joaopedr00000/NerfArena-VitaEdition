#pragma once
#include <cstdint>
namespace NerfMeshWork {
struct Stats { std::uint64_t parallelBatches=0,parallelTris=0,parallelUs=0,serialBatches=0,serialTris=0,serialUs=0,workerJobs=0,topologyHits=0,topologyTris=0,indexedDraws=0,verticesSaved=0,poseHits=0,poseMisses=0,poseVertices=0; };
inline Stats stats;
}
