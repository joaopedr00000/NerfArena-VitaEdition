"""Exercise actual portal, weapon and flash logic with a recording render device."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess as sp
t=Path(__file__).resolve().parent
src=r'''
#include <cassert>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <algorithm>
#include <string>
#include <vector>
#include <set>
#include "Art71.h"
struct vec3 {
 float x,y,z;
 vec3(float a=0):x(a),y(a),z(a){}
 vec3(float a,float b,float c):x(a),y(b),z(c){}
 vec3 operator+(vec3 v)const{return {x+v.x,y+v.y,z+v.z};}
 vec3 operator-()const{return {-x,-y,-z};}
 vec3 operator-(vec3 v)const{return *this+(-v);}
 vec3 operator*(float k)const{return {x*k,y*k,z*k};}
};
float dot(vec3 a,vec3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
struct vec4 {vec4(float,float=0,float=0,float=0){} vec4 operator*(float)const{return *this;}};
struct vec2 {vec2(float=0,float=0){}};
struct Coords {vec3 XAxis{1,0,0},YAxis{0,1,0},ZAxis{0,0,1};};
struct SceneNode {float FX=960,FY=544,FX2=480,FY2=272,FovAngle=90;};
enum {PF_Translucent=1,PF_Unlit=2,PF_TwoSided=4};
struct UnrealMipmap {int Width,Height,UBits,VBits;std::vector<unsigned char> Data;};
enum class TextureFormat {RGB8};
struct TextureInfo {uint64_t CacheID;int USize,VSize,NumMips;UnrealMipmap* Mips;TextureFormat Format;};
struct GouraudVertex {vec3 Point,Light;float Alpha;vec2 UV;};
struct RenderDevice {
 int draws=0,tiles=0;uint64_t id=0;
 void SetSceneNode(SceneNode*){}
 void DrawTile(SceneNode*,TextureInfo& t,float x,float y,float w,float h,float,float,float,float,float,vec4,vec4,int){
    assert(x+w*.5f==480&&y+h*.5f==272);assert(t.Mips->Data.size()==size_t(t.USize*t.VSize*3));tiles++;
 }
 void DrawGouraudTriangles(SceneNode*,TextureInfo& t,GouraudVertex* v,int n,int f){
    assert(n==4 && (f&PF_Translucent));assert(t.Mips->Data.size()==64*128*3);
    for(int i=0;i<12;i++)assert(std::isfinite(v[i].Point.x)&&v[i].Alpha==1);
    ++draws;id=t.CacheID;
 }
};
struct UClass {std::string Name;};
struct UActor {
 UClass* Class=nullptr;vec3 pos{600,0,0};
 virtual ~UActor()=default;
 bool bDeleteMe(){return false;}
 float CollisionHeight(){return 40;}
 float CollisionRadius(){return 40;}
 vec3 Location(){return pos;}
};
struct UWeapon:UActor{};
struct UTeleporter:UActor {bool active=true;bool bEnabled(){return active;}std::string URL(){return "target";}};
struct UObject {template<class T>static T* TryCast(UActor* a){return dynamic_cast<T*>(a);}};
struct ULevel{std::vector<UActor*> Actors;float time=0;float TimeSeconds(){return time;}} level;
struct Game{ULevel *Level=&level,*LevelInfo=&level;} game,*engine=&game;
int vitaLevelEpoch=1,vitaActorsVersion=1;
namespace NerfSessionLog{void Write(const char*,std::string){}}
int VitaConfigInt(const char*,int v){return v;}
'''
for h in ('Fx71.h','Portal71.h'):
    src+='\n'.join(l for l in (t/h).read_text().splitlines() if not l.startswith('#'))+'\n'
src+=r'''
int main(){
 SceneNode frame;RenderDevice dev;UTeleporter g;UWeapon w;
 UClass guns[]={{"SShot"},{"Ballzoka"},{"Turbofir"},{"Scatter"},{"MightyMo"},{"Pulsator"},{"TripleShot"},{"Hyperst"},{"Sidewind"},{"Whomper"},{"BallObjective"}};
 std::set<std::vector<unsigned char>> unique;
 for(int i=0;i<11;i++){w.Class=&guns[i];assert(Fx71::slot(&w)==(i<10?i+1:0));}
 for(int i=0;i<9;i++){Fx71::aim(&dev,frame,i);unique.insert(Fx71::image(i).Mips->Data);}
 assert(unique.size()==9&&dev.tiles==9);
 auto draw=[&](vec3 eye){NerfPortals::Draw(&dev,&frame,eye,Coords{});};
 draw(0);assert(!dev.draws);
 level.Actors={nullptr,&g};draw(0);assert(dev.draws==1);
 auto first=dev.id;level.time=.1f;draw(0);assert(dev.id!=first);
 level.Actors={&g};++vitaActorsVersion;draw(0);assert(dev.draws==3);
 g.active=false;draw(0);assert(dev.draws==3);g.active=true;
 draw({800,0,0});assert(dev.draws==3);
 draw({570,0,0});level.time+=.033f;draw({2100,0,0});
 Fx71::flash(&dev,frame,level.time);assert(dev.tiles==10);
 Fx71::flash(&dev,frame,level.time+.3f);assert(dev.tiles==10);
 level.Actors.clear();++vitaLevelEpoch;draw(0);assert(dev.draws==4);
}
'''
with TemporaryDirectory() as temp:
    exe=temp+'/fx'
    sp.run(['g++','-std=c++17','-O2','-I'+str(t),'-x','c++','-','-o',exe],input=src,text=True,check=True)
    sp.run([exe],check=True)
    print('FX71: weapon classes, distinct masks, portal animation, culling, slot compaction, flash and level change passed')
