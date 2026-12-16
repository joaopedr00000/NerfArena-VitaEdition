#pragma once
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdint>
namespace NerfAI62 {
template<class T,unsigned N> struct Nearest {
 struct Entry {T node{};float dist=0;};
 std::array<Entry,N> nodes{};
 unsigned count=0;
 const unsigned limit;
 explicit Nearest(unsigned requested=N):limit(std::min(requested,N)){}
 void add(T node,float dist){
  if(!std::isfinite(dist)||dist<0)return;
  // Only the first 'limit' entries can reach ActorReachable. Earlier ties win.
  if(!limit || (count==limit && dist>=nodes[count-1].dist))return;
  unsigned i=count;
  if(count<limit)++count;
  else --i;
  while(i && nodes[i-1].dist>dist){nodes[i]=nodes[i-1];--i;}
  nodes[i]={node,dist};
 }
};
struct Stuck {
 float elapsed=0,originX=0,originY=0,targetX=0,targetY=0;
 bool active=false;
 void clear(){active=false;elapsed=0;}
 bool update(float dt,float x,float y,float tx,float ty,float threshold){
  if(!active||(tx-targetX)*(tx-targetX)+(ty-targetY)*(ty-targetY)>64.f*64.f){
   active=true;elapsed=0;originX=x;originY=y;targetX=tx;targetY=ty;return false;
  }
  elapsed+=std::clamp(dt,0.f,.1f);
  if((x-originX)*(x-originX)+(y-originY)*(y-originY)>=threshold*threshold){
   originX=x;originY=y;elapsed=0;
  }
  if(elapsed>=.45f){clear();return true;}return false;
 }
};
inline unsigned attempts(unsigned bots){return bots>=12?12:20;}
inline unsigned seeds(unsigned bots){return bots>=12?4:6;}
inline float remain(float t,float fraction){return std::max(0.f,t)* (1.f-std::clamp(fraction,0.f,1.f));}
inline unsigned bots=0;
inline uint64_t scans=0,traces=0,fallbacks=0,stuck=0,direct=0,slideExit=0,slideRetry=0;
}
