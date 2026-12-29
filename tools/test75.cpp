#include "nerf75.h"
#include <cassert>
#include <random>
#include <cmath>
#include <cstdio>
#include <vector>

struct V { float x,y,z; };
static bool reference(V a,V b,V c,V e) {
    float start[]={a.x,a.y,a.z}, d[]={b.x-a.x,b.y-a.y,b.z-a.z};
    float lo[]={c.x-e.x,c.y-e.y,c.z-e.z}, hi[]={c.x+e.x,c.y+e.y,c.z+e.z};
    float l=0,h=1;
    for(int i=0;i<3;i++) {
        if(std::abs(d[i])<1e-6f) {
            if(start[i]<lo[i] || start[i]>hi[i]) return false;
        } else {
            float x=(lo[i]-start[i])/d[i], y=(hi[i]-start[i])/d[i];
            l=std::max(l,std::min(x,y)); h=std::min(h,std::max(x,y));
            if(l>h)return false;
        }
    }
    return true;
}
int main() {
    std::mt19937 r(75);
    struct Lamp {
        bool isStatic,persistent;
        bool bStatic() const {return isStatic;}
        bool bNoDelete() const {return persistent;}
    } fixed{true,false},kept{false,true},moving{false,false};
    Lamp* kinds[]={&fixed,&kept,&moving};
    std::vector<Lamp*> live;
    std::vector<char> flags;
    std::vector<size_t> old;
    for(int j=0;j<20000;++j) {
        if(live.empty() || (live.size()<128 && r()%2))live.push_back(kinds[r()%3]);
        else live.erase(live.begin()+r()%live.size());
        std::vector<size_t> now;
        for(size_t i=0;i<live.size();++i) if(live[i]!=&moving)now.push_back(i);
        assert(Nerf75::updateLeaves(flags,live)==(old!=now));
        old=now;
    }
    std::vector<uint8_t> file(512*1024),assembled(file.size());
    for(auto& b:file)b=uint8_t(r());
    for(int offset:{-1,0,1024,384*1024,512*1024}) for(size_t len:{1u,128u*1024,256u*1024}) {
        size_t transferred=0;
        std::fill(assembled.begin(),assembled.end(),0);
        const bool reuse=offset>=0 && size_t(offset)+len<=file.size() && len>=128*1024;
        bool ok=Nerf75::completeFile(assembled.data(),file.size(),reuse?file.data()+offset:nullptr,offset,len,
            [&](size_t pos,uint8_t* dst,size_t bytes){
                transferred+=bytes;
                std::memcpy(dst,file.data()+pos,bytes);
                return true;
            });
        assert(ok && assembled==file && transferred==file.size()-(reuse?len:0));
    }
    assert(!Nerf75::completeFile(assembled.data(),file.size(),file.data(),0,128*1024,
        [](size_t,uint8_t*,size_t){return false;}));
    uint8_t src[33]{}, dst[258]{};
    for(int w=1;w<=257;w++) for(int j=0;j<256;j++) {
        for(auto& b:src) b=r();
        src[0]=uint8_t(j);
        dst[w]=255;
        Nerf75::horizontal(src,dst,w);
        auto bit=[&](int x){return (src[x>>3]>>(x&7))&1;};
        for(int x=0;x<w;++x)
            assert(dst[x]==bit(std::max(0,x-1))+2*bit(x)+bit(std::min(w-1,x+1)));
        assert(dst[w]==255);
    }
    std::uniform_real_distribution<float> pos(-60000,60000), extent(2,8192);
    auto point=[&]{return V{pos(r),pos(r),pos(r)};};
    for(int j=0;j<200000;j++) {
        auto a=point(), b=point(), c=point();
        if(!(j%7)) b.x=a.x;
        V e{extent(r),extent(r),extent(r)};
        if(j%4==0) c=a;
        if(reference(a,b,c,e)) assert(!Nerf75::Segment<V>(a,b).outside(c,e));
    }
    Nerf75::Group g;
    g.add(0,false,9);g.add(31,true,18);g.add(255,true,42);
    assert(g.mixed() && g.mask[0]==0x80000000u && g.mask[7]==0x80000000u && g.stamp==9);
    g.add(256,true,43);
    assert(!g.mixed());
    uint8_t a[520]{},b[520]{};
    for(int n=1;n<=512;n++) {
        assert(Nerf75::equal(a+1,b+3,n));
        for(int i=0;i<n;i++) {
            b[3+i]=1;
            assert(!Nerf75::equal(a+1,b+3,n));
            b[3+i]=0;
        }
    }
    std::puts("B75 shadow rows, mover bounds, light membership and byte comparison passed");
}
