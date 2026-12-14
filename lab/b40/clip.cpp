// Compare both polygon implementations using the same projection, real
// bit rows, fill order and polygon input. Only Vita math and logging are stubbed.
#include <algorithm>
#include <cassert>
#include <cfloat>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <random>
#include <string>
#include <vector>
#include "VitaClipBits.h"
struct vec3 { float x,y,z; };
struct vec4 {
    float x=0,y=0,z=0,w=0;
    vec4()=default;
    vec4(float a,float b,float c,float d):x(a),y(b),z(c),w(d){}
    vec4(vec3 a,float d):x(a.x),y(a.y),z(a.z),w(d){}
    vec4 operator+(vec4 a) const {return {x+a.x,y+a.y,z+a.z,w+a.w};}
    vec4 operator-(vec4 a) const {return {x-a.x,y-a.y,z-a.z,w-a.w};}
    vec4 operator*(float a) const {return {x*a,y*a,z*a,w*a};}
};
float dot(vec4 a,vec4 b){return a.x*b.x+a.y*b.y+a.z*b.z+a.w*b.w;}
struct Matrix { vec4 operator*(vec4 p) const {return {p.x,p.y,p.z,1.f};} };
vec4 VitaMulPoint(Matrix m,float x,float y,float z){return m*vec4(x,y,z,1);}
int VitaConfigInt(const char*,int v){return v;}
void LogMessage(const std::string&){}
#define VITA_LAP_START
#define VITA_LAP(x)
#include "NerfClipOptions.h"
struct BspVert { int Vertex,Side; };
struct BspClipper {
    Matrix WorldToProjection;
    vec4 PortalPlane,VitaStripLeft,VitaStripRight;
    bool VitaStrip=false,VitaUseBits=true;
    int ViewportWidth=129,ViewportHeight=67,VitaKeepX0=0,VitaKeepX1=129;
    const int* VitaPointIndex=nullptr;
    std::vector<vec4> VitaPointPos;
    std::vector<uint32_t> VitaPointStamp;
    std::vector<float> VitaPointDist,VitaLineMin,VitaLineMax;
    unsigned numTris=0,VitaPointGen=1;
    VitaClipBits VitaBits;
    std::vector<int> fills;
    BspClipper(){VitaBits.Resize(ViewportWidth,ViewportHeight);}
    bool IsVisible(int y,int l,int r){return VitaBits.IsVisible(y,l,r);}
    bool DrawSpan(int y,int l,int r,bool solid){
        if(!solid)return IsVisible(y,l,r);
        // B43 skips wholly covered rows. Compare the exact submission
        // sequence for every other row, plus the complete coverage bitmap.
        if (!VitaUseBits || IsVisible(y,0,ViewportWidth))
            fills.push_back((y<<16)+(l<<8)+r);
        return VitaBits.Fill(y,l,r);
    }
    bool VitaCheckPolygon(const vec3*,uint32_t,bool,const BspVert*);
    bool Original(const vec3*,uint32_t,bool);
};
#include "OldPolygon.h"
#include "NewPolygon.h"

int main(){
    std::mt19937 rng(41);
    for(int w : {1,9,31,32,33,63,65,129,512}){
        VitaClipBits rows;
        rows.Resize(w,24);
        for (unsigned i=0;i<18000;i++){
            if (i%127==0) rows.Clear();
            int t=rng()%24,b=t+rng()%(25-t);
            int x=int(rng()%(w+40))-20,y=int(rng()%(w+40))-20;
            if (i%2) rows.Fill(t,x,y);
            bool ref=false;
            for(int j=t;j<b;++j) ref |= rows.IsVisible(j,x,y);
            assert(rows.AnyOpen(t,b,x,y)==ref);
        }
    }
    BspClipper ref,now;
    std::uniform_real_distribution<float> pos(-1.6f,1.6f);
    for(int i=0;i<30000;++i){
        if(i%31==0){
            ref.VitaBits.Clear();
            ref.PortalPlane=i%2?vec4(0,0,0,1):vec4(.5f,-.4f,.15f,.2f);
            ref.VitaUseBits=i%3!=0;
            ref.VitaStrip=i%5==0;
            ref.VitaStripLeft={1,0,0,.6f};
            ref.VitaStripRight={-1,0,0,.6f};
            ref.VitaKeepX0=ref.VitaStrip?27:0;
            ref.VitaKeepX1=ref.VitaStrip?102:129;
            now=ref;
        }
        ref.fills.clear();now.fills.clear();
        const int n=3+rng()%30;
        vec3 v[32];
        float x=pos(rng),y=pos(rng),r=.05f+std::abs(pos(rng)),z=pos(rng);
        for(int j=0;j<n;j++){
            float a=6.28318531f*j/n;
            v[j]={x+r*std::cos(a),y+r*std::sin(a),z+.2f*std::sin(a)};
        }
        if(i%7==0)std::reverse(v,v+n);
        if(i%9==0 && n>6)std::swap(v[1],v[5]); // irregular polygon fallback
        if(i%13==0)v[1]=v[0]; // zero-length edge
        if(i%17==0)v[2].y=v[1].y; // horizontal edge
        bool solid=i%3!=0;
        vec3 scattered[65]{};
        BspVert order[32];
        for(int k=0;k<n;++k) {
            order[k]={64-2*k,-1};
            scattered[order[k].Vertex]=v[k];
        }
        const bool direct=(i%4)!=0;
        bool expected=ref.Original(v,n,solid);
        bool actual=now.VitaCheckPolygon(direct?scattered:v,n,solid,direct?order:nullptr);
        assert(actual==expected && ref.numTris==now.numTris);
        assert(ref.VitaBits.bits==now.VitaBits.bits && ref.fills==now.fills);
    }
    std::puts("162000 rectangle and 30000 polygon checks passed");
}
