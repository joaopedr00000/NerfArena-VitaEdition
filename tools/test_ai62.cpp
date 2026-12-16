#include "ai62.h"
#include <cassert>
#include "sweep52.h"
#include <cstdio>
using namespace NerfAI62;
int main(){
 Nearest<int,3> n;n.add(1,100);n.add(2,1);n.add(3,20);n.add(4,2);n.add(5,NAN);assert(n.count==3&&n.nodes[0].node==2&&n.nodes[1].node==4&&n.nodes[2].node==3);
 // Stable reference with ties, late winners and both bot budgets.
 for(unsigned cap:{0u,1u,12u,20u,24u}){
  Nearest<int,20> best(cap);
  std::vector<std::pair<float,int>> all;
  for(int j=0;j<512;++j){
   float d=float((j*97+j*j)%47);
   best.add(j,d);all.emplace_back(d,j);
   std::sort(all.begin(),all.end());
   assert(best.count==std::min(std::min(cap,20u),unsigned(all.size())));
   for(unsigned k=0;k<best.count;++k)assert(best.nodes[k].node==all[k].second);
  }
 }
 NerfSweep52::Key key{};
 for(unsigned i=1;i<2048;++i){
  key.serial=i;key.bits[3]=i*i;
  uint32_t h=i*2654435761u;
  for(auto w:key.bits){h=(h^w)*16777619u;h^=h>>16;}
  for(unsigned sets:{1u,32u,127u,1024u,2048u})assert(key.bucket(sets)==h%sets);
 }
 Stuck s;assert(!s.update(.01,0,0,100,0,5));for(int i=0;i<4;++i)assert(!s.update(.1,0,0,100,0,5));assert(s.update(.1,0,0,100,0,5));
 for(int i=0;i<20;++i)assert(!s.update(.1,i*6,0,1000,0,5));
 assert(attempts(16)<attempts(4)&&seeds(16)<seeds(4));assert(std::abs(remain(.02f,.5f)-.01f)<1e-6f);assert(remain(.02f,1)==0);
 puts("B63 nearest candidates, stuck detector, population budget and slide time passed");
}
