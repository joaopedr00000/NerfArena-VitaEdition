#include "b66_mesh.h"
#include <cassert>
#include <iostream>
using namespace NerfMesh66;
int main(){
 auto p=encode({123,456,789,2,3,1});Beat b{};
 assert(decode(p.data(),p.size(),b)&&b.room==123&&b.boot==456&&b.seq==789&&b.id==2);
 assert(!decode(p.data(),p.size()-1,b));p[23]=1;assert(!decode(p.data(),p.size(),b));
 Mesh m(4,15,123,0,-1);
 for(unsigned i=1;i<=3;++i)assert(m.receive({123,100+i,1,uint8_t(i),0,0},1000000));
 assert(m.status(1000000).host==0);
 auto s=m.status(2100000);assert(s.host==1&&s.humans==4&&s.bots==0);
 assert(!m.receive({123,101,1,1,0,0},2200000));
 assert(!m.receive({124,101,2,1,0,0},2200000));
 assert(m.receive({123,102,2,2,0,0},2500000));
 assert(m.receive({123,103,2,3,0,0},2500000));
 s=m.status(2900000);assert(s.host==2&&s.humans==3&&s.bots==1&&s.owners[0]==2);
 s=m.status(4500000);assert(s.host==4&&s.humans==1&&s.bots==3);
 assert(s.owners[0]==4&&s.owners[1]==4&&s.owners[2]==4);
 assert(m.receive({123,400,1,1,0,0},4600000));
 s=m.status(4600000);assert(s.host==1&&s.humans==2&&s.bots==2&&s.owners[0]==1&&s.owners[1]==4);
 assert(botTarget(4,-1)==0&&botTarget(5,-1)==0&&botTarget(3,-1)==1&&botTarget(7,5)==1&&botTarget(2,0)==0);
 std::cout<<"B66 mesh codec, liveness, host candidate and bot policy passed\n";
}
