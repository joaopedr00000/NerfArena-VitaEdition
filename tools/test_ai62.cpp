#include "ai62.h"
#include <cassert>
#include <cstdio>
using namespace NerfAI62;
int main(){
 Nearest<int,3> n;n.add(1,100);n.add(2,1);n.add(3,20);n.add(4,2);n.add(5,NAN);assert(n.count==3&&n.nodes[0].node==2&&n.nodes[1].node==4&&n.nodes[2].node==3);
 Stuck s;assert(!s.update(.01,0,0,100,0,5));for(int i=0;i<4;++i)assert(!s.update(.1,0,0,100,0,5));assert(s.update(.1,0,0,100,0,5));
 for(int i=0;i<20;++i)assert(!s.update(.1,i*6,0,1000,0,5));
 assert(attempts(16)<attempts(4)&&seeds(16)<seeds(4));assert(std::abs(remain(.02f,.5f)-.01f)<1e-6f);assert(remain(.02f,1)==0);
 puts("B62 nearest candidates, stuck detector, population budget and slide time passed");
}
