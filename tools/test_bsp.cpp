// Exercise the same generated BSP kernels in full-list and first-hit modes.
#include "Precomp.h"
#include <random>
#include <cassert>
#include <cstring>
#include "Collision/BottomLevel/TraceAABBModel.h"
#include "Collision/BottomLevel/TraceRayModel.h"
#include "Collision/BottomLevel/OverlapAABBModel.h"
void Exception::Throw(const std::string& text) { throw std::runtime_error(text); }
int n[3]{};
void check(int i, const CollisionHitList& reference, const CollisionHitList& compact) {
    assert(reference.empty() == compact.empty());
    if (reference.empty()) return;
    assert(compact.end() - compact.begin() == 1);
    if (reference.end() - reference.begin() > 1) n[i]++;
    const auto& a = reference.front();
    const auto& b = compact.front();
    assert(a.Actor==b.Actor && a.Node==b.Node && a.NodeHead==b.NodeHead && a.Fraction==b.Fraction && a.Normal==b.Normal);
}
int main(){
 UModel m;
 UActor owner;
 int num=33;
 for(int i=0;i<num;i++){
    BspNode b;
    const float z= float((i/2)%9-4);
    b.PlaneW=z;
    b.CollisionBound=static_cast<int>(m.LeafHulls.size());
    m.LeafHulls.push_back(-1);
    float box[]={-18,-18,z-1,18,18,z+1};
    for(float a:box){
       int32_t bits;
       std::memcpy(&bits,&a,4);
       m.LeafHulls.push_back(bits);
    }
    b.VertPool=static_cast<int>(m.Vertices.size());
    for(auto pt:{vec3(-18,-18,z),vec3(18,-18,z),vec3(0,18,z)}){
       m.Vertices.push_back({static_cast<int>(m.Points.size())});
       m.Points.push_back(pt);
    }
    b.Front=(i+1==num)?-1:i+1;
    m.Nodes.push_back(b);
 }
 std::mt19937 rng(169);
 std::uniform_real_distribution<float> range(-27.f,27.f);
 for(int i=0;i<20000;++i) {
    dvec3 p(range(rng),range(rng),range(rng));
    dvec3 dir = normalize(dvec3(range(rng),range(rng),range(rng)));
    dvec3 e = dvec3(1+std::abs(range(rng))/6);
    check(0, TraceAABBModel().Trace(&owner,&m,p,0,dir,67,e,false), TraceAABBModel(true,true,true).Trace(&owner,&m,p,0,dir,67,e,false));
    check(1, TraceRayModel().Trace(&owner,&m,p,0,dir,67,false), TraceRayModel(true).Trace(&owner,&m,p,0,dir,67,false));
    check(2, OverlapAABBModel().TestOverlap(&owner,&m,vec3(p),vec3(e),false), OverlapAABBModel(true).TestOverlap(&owner,&m,vec3(p),vec3(e),false));
 }
 // More than 64 deferred siblings. Only the deepest leaf intersects.
 UModel deep;
 deep.LeafHulls=m.LeafHulls;
 deep.Nodes.resize(325);
 for (int i=0;i<161;++i) {
    deep.Nodes[i].Front=162+i;
    deep.Nodes[i].Back=i+1;
 }
 deep.Nodes[161].CollisionBound=0;
 for (bool worker : {false,true}) {
    TraceAABBModel tracer(true,worker,false);
    auto hits=tracer.Trace(&owner,&deep,dvec3(-25,0,0),0,dvec3(1,0,0),60,dvec3(5),false);
    assert(!hits.empty() && hits.front().Node==&deep.Nodes[161]);
 }
 for (int count : n) assert(count > 0);
 printf("20000 BSP queries per model passed, multihit sweeps=%d rays=%d overlaps=%d\n",n[0],n[1],n[2]);
}
