#include "NerfLab08Plan.h"
#include <cassert>
int main(){
    using namespace NerfLab08;
    for(int i=0;i<Count;++i){
        profile.store(i);
        assert(Mesh(true)==(i!=1));
        assert(MeshMin(384)==(i==2?128u:i==3?768u:384u));
        assert(Clip(true)==(i!=4));assert(NavDirect()==(i==5));
        assert(Light(768)==(i==6?512:768));assert(Accumulate(4096)==(i==6?2048:4096));
    }
    assert(Count*(Warm+Measure)==880 && Cap==1140);
}
