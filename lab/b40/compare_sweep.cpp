// Binary transcript of every hit, independent of model addresses. Build
// once with B43 and once with B44 and compare the complete byte streams.
#include "Precomp.h"
#include "Collision/BottomLevel/TraceAABBModel.h"
#include <cassert>
#include <cstring>
#include <cstdio>
#include <random>
void Exception::Throw(const std::string& message) {throw std::runtime_error(message);}
template<class T> void put(T v) { assert(std::fwrite(&v,sizeof(v),1,stdout)==1); }
int main(){
    UModel model;
    UActor owner;
    model.Nodes.resize(35);
    for (int i=0;i<31;++i) {
        auto& node=model.Nodes[i];
        node.PlaneW=i%7-3;
        node.PlaneX=.6f; node.PlaneY=.8f; node.PlaneZ=0;
        node.Front=i<15 ? 2*i+1 : -1;
        node.Back=i<15 ? 2*i+2 : -1;
        if(i==4) node.Front=-1;
        if(i==5) node.Back=-1;
        node.CollisionBound=model.LeafHulls.size();
        for(int j : {31,32,33,34,-1}) model.LeafHulls.push_back(j);
        for(float f : {-13.f,-13.f,-13.f,13.f,13.f,13.f}){
            int32_t bits; std::memcpy(&bits,&f,4); model.LeafHulls.push_back(bits);
        }
    }
    for(int i=31;i<35;++i) {
        auto& n=model.Nodes[i];
        n.PlaneX=i&1?.6f:-.6f; n.PlaneY=i<33?.8f:-.8f;
        n.PlaneZ=0; n.PlaneW=8;
    }
    std::mt19937 rng(44);
    std::uniform_real_distribution<float> val(-26,26);
    unsigned total=0;
    for(int i=0;i<12000;++i){
        model.Nodes[31].PlaneW=4+i%7;
        TraceAABBModel t(i&1,i&2,i&4);
        dvec3 start(val(rng),val(rng),val(rng)), dir=normalize(dvec3(val(rng),val(rng),val(rng)));
        auto hits=t.Trace(&owner,&model,start,0,dir,52,dvec3(1+i%5),false);
        put(int(hits.end()-hits.begin()));
        for(auto& h:hits) {
            put(int(h.Node-model.Nodes.data())); put(h.Fraction);
            put(h.Normal.x);put(h.Normal.y);put(h.Normal.z);++total;
        }
    }
    assert(total>1000);
}
