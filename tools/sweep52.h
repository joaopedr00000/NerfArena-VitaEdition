#pragma once
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <vector>

// Engine thread only. Store the static BSP result before merging dynamic
// actor/mover hits and before adjusting the movement margin. No UObject or
// BSP pointers survive a trace. Keys are bit exact, including signed zero.
namespace NerfSweep52 {
struct Key {
    uint32_t serial, epoch, mask, bits[8];
    uint64_t scope;
    size_t bucket(size_t buckets) const {
        uint32_t h=serial*2654435761u + mask;
        for (auto word:bits) {
            h=(h^word)*16777619u;
            h^=h>>16;
        }
        // Default 4096 entries form 1024 sets. Keep modulo for custom sizes.
        if((buckets & (buckets-1))==0)return h & (buckets-1);
        return h%buckets;
    }
    bool operator==(const Key& k) const {
        return serial==k.serial && epoch==k.epoch && mask==k.mask && scope==k.scope &&
               std::memcmp(bits,k.bits,sizeof(bits))==0;
    }
};
template<class Point>
Key MakeKey(uint32_t serial, int epoch, uint64_t scope, const Point& a, const Point& b,
            float height, float radius, bool visibility) {
    Key k{serial,uint32_t(epoch),unsigned(visibility),{},scope};
    float values[]={a.x,a.y,a.z,b.x,b.y,b.z,height,radius};
    static_assert(sizeof(values)==sizeof(k.bits));
    std::memcpy(k.bits,values,sizeof(values));
    return k;
}
struct Entry {
    Key key{};
    // -1 means the static world was clear.
    int node=-1;
    float fraction=0,x=0,y=0,z=0;
};
struct Cache {
    std::vector<Entry> entries;
    bool attempted=false;
    Entry* probe(const Key& key,bool& hit) {
        hit=false;
        if(!key.serial || entries.size()<4)return nullptr;
        const size_t base=key.bucket(entries.size()/4)*4;
        auto* first=entries.data()+base;
        for(unsigned i=0;i<4;++i) {
            if(first[i].key==key){hit=true;return first+i;}
            if(!first[i].key.serial)return first+i;
        }
        return first+((victim++)&3u);
    }
    unsigned victim=0;
};
template<class Model,class Actor,class Hits>
bool restore(const Entry& e, Model& model, Actor* owner, Hits& hits) {
    if(e.node==-1)return true;
    if(size_t(e.node)>=model.Nodes.size())return false;
    auto* node=&model.Nodes[e.node];
    hits.push_back({e.fraction,{e.x,e.y,e.z},owner,node,node});
    return true;
}
template<class Model,class Actor,class Hits>
void save(Entry& e,const Key& key,Model& model,Actor* owner,const Hits& hits) {
    if (hits.empty()){e.node=-1;e.key=key;return;}
    const auto& h=hits.front();
    if(hits.end()-hits.begin()!=1 || h.Actor!=owner || !h.Node || h.Node!=h.NodeHead)return;
    // TraceAABBModel returns a node of this model's contiguous array.
    e.node=int(h.Node-model.Nodes.data());
    e.fraction=h.Fraction;
    e.x=h.Normal.x;e.y=h.Normal.y;e.z=h.Normal.z;
    e.key=key;
}

// The ray is extended one unit in the engine. Retain two units of slack
// for the margin and rounding. Movers and custom box physics bypass this.
template<class Point>
struct Bounds {
    Point lo,hi;
    Bounds(const Point& a,const Point& b,float height,float radius) {
        const float r=std::max(radius,0.f)+2.f, h=std::max(height,0.f)+2.f;
        lo={std::min(a.x,b.x)-r,std::min(a.y,b.y)-r,std::min(a.z,b.z)-h};
        hi={std::max(a.x,b.x)+r,std::max(a.y,b.y)+r,std::max(a.z,b.z)+h};
    }
    bool outside(const Point& p,float height,float radius) const {
        return radius>=0 && height>=0 && (p.x+radius<lo.x || p.x-radius>hi.x ||
            p.y+radius<lo.y || p.y-radius>hi.y || p.z+height<lo.z || p.z-height>hi.z);
    }
};

// Stopping requires two consecutive full attempts on the same static
// obstacle with no movement, no consumed time and no response from the AI.
template<class Node>
struct Retry {
    Node* previous=nullptr;
    bool stop(Node* wall,bool unchanged) {
        const bool repeated=wall && unchanged && previous==wall;
        previous=unchanged ? wall : nullptr;
        return repeated;
    }
};
}
