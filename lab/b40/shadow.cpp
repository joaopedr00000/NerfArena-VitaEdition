#include <cassert>
#include <random>
#include <cstdio>
#include <vector>
#include <thread>
#include <algorithm>
#include "NerfShadowBlur.h"
using namespace std;
template<class T> using Array=vector<T>;
#include "Light/Shadowmap.h"
struct LightMapIndex { int UClamp=1,VClamp=1,DataOffset=3; };
struct UModel { vector<uint8_t> LightBits; LightMapIndex LightMap[1]; };
int VitaConfigInt(const char*,int) {return 1;}
namespace VitaJobs {
bool asyncActive=false;
template<class Job,class T> void Run(Job job,T* ptr,int count){
 assert(count==3);thread a(job,ptr,0),b(job,ptr,2);job(ptr,1);a.join();b.join();
}
}
#include "HostShadow.h"
int main(){
    Shadowmap map;
    UModel model;
    mt19937 rng(41);
    unsigned long total=0;
    for (int i=0; i<700;++i) {
        int w=1+rng()%139,h=1+rng()%137;
        auto& lm=model.LightMap[0];
        lm.UClamp=w; lm.VClamp=h;
        auto pitch=(w+7)/8;
        model.LightBits.resize(3+pitch*h*2);
        for(auto& b:model.LightBits)b=rng();
        int j=i%2;
        bool clear=i%4<2;
        if(clear)map.Clear(&model,0);else map.Load(&model,0,j);
        assert(map.Width()==w && map.Height()==h);
        auto bits=model.LightBits.data()+3+j*pitch*h;
        for(int y=0;y<h;++y)for(int x=0;x<w;++x) {
            float v=0;
            for(int oy=-1;oy<2;++oy)for(int ox=-1;ox<2;++ox){
                int r=clamp(y+oy,0,h-1),c=clamp(x+ox,0,w-1);
                if((bits[r*pitch+(c>>3)]>>(c&7))&1)
                   v+=0.125f*(ox?1:2)*(oy?1:2);
            }
            assert(map.Pixels()[y*w+x] == (clear?1.f:v));++total;
        }
    }
    printf("%lu exact shadow values, including concurrent jobs and resizes\n",total);
}
