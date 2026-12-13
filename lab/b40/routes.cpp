#include "VitaJobs.h"
#include "NerfRouteSolver.h"
#include "route_index.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>

namespace NerfCacheBudget {
static size_t Headroom(){ return 140u<<20; }
static size_t Reserve(){return 64u<<20;}
static bool CanAllocate(size_t n){return n<Headroom()-Reserve();}
}
namespace NerfFrameMetrics {
static uint64_t Now(){return sceKernelGetProcessTimeWide();}
struct Scope {
 uint64_t& ref;
 uint64_t start;
 Scope(uint64_t& t):ref(t),start(Now()){}
 ~Scope(){ref+=Now()-start;}
};
}
#include "HostRouteStage.h"
template<class T>using Array=std::vector<T>;
struct vec3 {float x,y,z; vec3 operator-(vec3 b) const {return {x-b.x,y-b.y,z-b.z};}};
static float dot(vec3 a,vec3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
// Only the fields read by the generated path search are modeled.
struct UNavigationPoint {
 UNavigationPoint* next=nullptr;
 bool seed=false;
 std::vector<int> paths;
 UNavigationPoint* nextNavigationPoint(){return next;}
 bool bPlayerOnly(){return false;}
 bool bEndPoint(){return seed;}
 vec3 Location(){return {120,0,0};}
 auto& upstreamPaths(){return paths;}
};
struct Level {
 struct Link { UNavigationPoint* startActor; int distance; bool bPruned=false; float collisionRadius=36,collisionHeight=40; };
 std::vector<Link> ReachSpecs;
 UNavigationPoint* first=nullptr;
 UNavigationPoint* NavigationPointList(){return first;}
};
struct UPawn {
 ::Level world;
 ::Level* Level(){return &world;}
 ::Level* XLevel(){return &world;}
 float CollisionRadius(){return 20;}
 float CollisionHeight(){return 30;}
 bool bIsPlayer(){return false;}
 vec3 Location(){return {0,0,0};}
};
#include "HostRoutes.h"
int main(){
 UPawn p;
 std::vector<UNavigationPoint> v(1001);
 p.world.first=&v[0];v[0].seed=true;
 for(unsigned i=1;i<v.size();i++){
    v[i-1].next=&v[i];
    v[i].paths.push_back(i-1);
    p.world.ReachSpecs.push_back({&v[i-1],1});
 }
 for(int k=0;k<300;k++){
   p.world.ReachSpecs[0].distance=k+1;
   NerfInventoryRoutes outer;
   assert(outer.Build(&p));
   if(k%2==0){
     NerfInventoryRoutes nested;
     assert(nested.Build(&p));
     std::vector<UNavigationPoint*> path;
     int32_t cost=0;
     assert(nested.Get(&p,&v[800],path,cost) && cost==800+k && path.size()==801);
   }
   std::vector<UNavigationPoint*> path;
   int32_t cost=0;
   assert(outer.Get(&p,&v.back(),path,cost) && cost==1000+k && path.size()==v.size());
   for(unsigned i=0;i<path.size();i++)assert(&v[i]==path[i]);
   std::vector<UNavigationPoint*> shortPath;
   assert(outer.Get(&p,&v[4],shortPath,cost) && cost==4+k && shortPath.size()==5);
   NerfInventoryRoutes hit;
   assert(hit.Build(&p) && hit.cacheHit);
 }
 const auto& metrics=NerfRouteStage::stats;
 assert(metrics.submitted==300 && metrics.cacheHits==300 && metrics.busy==150);
 HostKernel::Shutdown();
 printf("300 jobs with 1000 links, 150 nested calls and 300 cache hits passed. Worker claims %u/%u\n",VitaJobs::executed[1].load(),VitaJobs::executed[2].load());
}
