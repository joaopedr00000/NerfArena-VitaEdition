#include "cpu_faces.h"
#include "scene_budget.h"
#include "../work/flipendo/vita/NerfShadowBlur.h"
#include <cassert>
#include <limits>
#include <random>

int main() {
    using namespace NerfScene;
    for (double time : {500.,879.,880.,1300.}) {
        WalkPolicy p;
        for (unsigned i=0; i<2*p.pairs; ++i) {
            assert(p.want() == bool(i%2));
            assert(p.finish(p.want(),i==3 ? 100000. : p.want()?time:1000.) == (i+1==2*p.pairs));
        }
        assert(p.holdFrames==(time>1150. ? 2*p.hold : p.hold));
        for (unsigned i=0;i<p.holdFrames;++i) {
            assert(p.want()==(time<880.));
            p.finish(p.want(),1);
        }
        assert(!p.want() && p.step==0);
        p.finish(false,0);
        p.finish(false,0);
        assert(!p.want() && p.step==2*p.pairs);
    }
    WalkPolicy repeated;
    for (unsigned multiplier : {2u,4u,8u,8u,1u}) {
        for (unsigned j=0;j<2*repeated.pairs;++j)
            repeated.finish(repeated.want(),repeated.want()?(multiplier==1?500.:1500.):1000.);
        assert(repeated.holdFrames==multiplier*repeated.hold);
        for (unsigned j=0;j<repeated.holdFrames;++j) repeated.finish(repeated.want(),1);
    }
    struct Point { float x,y,z; };
    std::mt19937 rng(4127);
    LightBounds b;
    for (int n : {1,127,128,129,1024,2013,16384}) {
        std::vector<Point> points(n);
        for(int i=0;i<n;++i) points[i]={float(i%32)-float(i/32)*.25f,float(i/32),float(i/16)};
        b.build(points.data(),n);
        assert(b.usable && b.range(Point{1,1,1},0,n).count==n);
        assert(b.range(Point{10000,1,1},10,n).count==0);
        for(int j=0;j<80;++j) {
            auto l=points[rng()%n];
            float rad=1+float(rng()%75);
            l.x+=rad;
            Span s=b.range(l,rad,n);
            assert(s.first%128==0 && s.first+s.count<=n);
            for(int i=0;i<n;++i) {
                float x=l.x-points[i].x,y=l.y-points[i].y,z=l.z-points[i].z;
                if(x*x+y*y+z*z<=rad*rad) assert(i>=s.first && i<s.first+s.count);
            }
        }
        points.back().x=std::numeric_limits<float>::quiet_NaN();
        b.build(points.data(),n);
        assert(!b.usable && b.range(Point{10000,1,1},10,n).count==n);
    }
    for(int w : {1,7,8,9,16,63,128,129}) for(int h : {1,2,6,7,16,63,128}) {
        int pitch=(w+7)/8;
        std::vector<uint8_t> bits(pitch*h), tmp(w*(h+6)), orig(w*h);
        std::vector<float> dst(w*h), expected(w*h);
        for(auto& v : bits) v=rng();
        for(int y=0;y<h;++y)
            NerfShadowBlur::Horizontal(bits.data()+y*pitch,orig.data()+y*w,w);
        for(int y=0;y<h;++y)
            NerfShadowBlur::Vertical(orig.data()+std::max(y-1,0)*w,orig.data()+y*w,
                orig.data()+std::min(y+1,h-1)*w,expected.data()+y*w,w);
        for (int parts : {1,3}) {
            std::fill(dst.begin(),dst.end(),-1.f);
            for(int part=parts-1;part>=0;--part)
                NerfShadowBlur::Rows(bits.data(),tmp.data(),dst.data(),w,h,pitch,part,parts);
            assert(dst==expected);
        }
    }
    Faces<int> f;
    int key[2], index=0, groups=0;
    auto emit=[&](const int* v,unsigned n,uint32_t state) {
        assert(n>0 && n<=f.limit);
        ++groups;
        for(unsigned j=0;j<n*3;++j,++index) {
            assert(v[j]==index && state==unsigned(index/3>=29));
            assert(f.texture==&key[index/3>=17]);
        }
    };
    for(int i=0;i<100;++i) {
        auto* texture=&key[i>=17];
        if(f.different(texture,i>=29)) f.flush(emit);
        auto* v=f.begin(texture,i>=29);
        for(int j=0;j<3;++j) v[j]=i*3+j;
        if(++f.count==f.limit) f.flush(emit);
    }
    f.flush(emit);
    f.flush(emit);
    assert(index==300 && groups==5);
}
