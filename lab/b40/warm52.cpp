// Feed the actual prepared lightmap admission and consumption code with
// deterministic surfaces, a fake clock and a builder that counts work.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <unordered_map>
#include <vector>
using std::size_t;
int budget=1200;
int VitaConfigInt(const char*,int){return budget;}
bool VitaLightmapsOn(){return true;}
namespace NerfFrameMetrics {
    unsigned warmHits=0;
    uint64_t now=1;
    uint64_t Now(){return now;}
}
namespace NerfCacheBudget {
    size_t bytes=32000000;
    size_t Allowance(){return bytes;}
}
namespace NerfSessionLog {void Write(const char*, const std::string&){}}
enum {LT_Steady=1,LE_None=0,LE_Warp=2,LE_CloudCast,LE_NonIncidence,PF_Unlit=8};
struct vec3 {float x=0,y=0,z=0;};
struct Coords {vec3 Origin,XAxis,YAxis,ZAxis;};
struct Lamp {
    struct {int LastUpdate=7;} Light;
    int type=LT_Steady,effect=LE_None;
    bool steady=true;
    bool bStatic(){return steady;}
    int LightType(){return type;}
    int LightEffect(){return effect;}
};
struct Node {int NumVertices=4,Surf=0,Zone1=0;};
struct Surface {int LightMap=0,PolyFlags=0,pBase=0,vTextureU=0,vTextureV=0,vNormal=0;};
struct LightMap {int LightActors=0,UClamp=8,VClamp=8,LMCacheID=32;};
struct Zone {
    int AmbientHue(){return 1;}
    int AmbientSaturation(){return 2;}
    int AmbientBrightness(){return 3;}
} zone;
struct Model {
    std::vector<Node> Nodes{{},{}};
    std::vector<Surface> Surfaces{{}};
    std::vector<struct LightMap> LightMap{{}};
    std::vector<vec3> Points{{}},Vectors{{}};
    std::vector<Lamp*> Lights;
    std::vector<int> Zones{0};
} model;
struct Level {struct Model* Model=&model;} level;
struct Engine {
    struct {bool IsNerfArenaBlast(){return true;}} LaunchInfo;
    struct Level* Level=&level;
    Zone* LevelInfo=&zone;
    Zone* GetZoneActor(int){return &zone;}
} data,*engine=&data;
struct LightSystem {
    struct {
        unsigned calls=0;
        void Setup(Model*,Coords&,int){}
        void SetAmbientLight(Zone*){}
        void AddStaticLights(Model*,int){++calls;NerfFrameMetrics::now+=2000;}
        void SaveStaticLight(std::vector<vec3>& out){out.resize(64);}
    } Builder;
    struct WarmMap52 {std::vector<vec3> colors; int stamp; Coords coords;};
    std::unordered_map<uint64_t,WarmMap52> warmed52;
    void CheckLight(Lamp*){}
    void WarmMaps52();
    bool draw(uint64_t cacheID,int lastStaticUpdate,Coords coords,bool dynamicMover=false,size_t vitaTexels=64){
        struct {std::vector<vec3> StaticLightColors;int LastStaticUpdate=-1;} texture;
        auto* lmtexture=&texture;
        auto* model=engine->Level->Model;
        auto vitaSameBits=[](vec3 a,vec3 b){return !std::memcmp(&a,&b,sizeof(vec3));};
        #include "HostWarmDraw.h"
        return texture.LastStaticUpdate==lastStaticUpdate && texture.StaticLightColors.size()==vitaTexels;
    }
};
#include "HostWarm.h"
int main(){
    Lamp lamp;
    model.Lights={&lamp,nullptr};
    LightSystem light;
    constexpr uint64_t id=(uint64_t(32)<<32)|0x01020301;
    light.WarmMaps52();
    assert(light.Builder.calls==1 && light.warmed52.size()==1);
    assert(!light.draw(id,7,{},true) && !light.draw(id+1,7,{}));
    assert(light.draw(id,7,{}) && !light.draw(id,7,{}));
    light.WarmMaps52();assert(!light.draw(id,8,{}));
    light.WarmMaps52();assert(!light.draw(id,7,{{1,2,3}}));
    light.WarmMaps52();assert(!light.draw(id,7,{},false,65));
    assert(NerfFrameMetrics::warmHits==1 && light.warmed52.empty());
    lamp.steady=false;light.WarmMaps52();lamp.steady=true;
    lamp.effect=11;light.WarmMaps52();lamp.effect=LE_None;
    lamp.type=4;light.WarmMaps52();lamp.type=LT_Steady;
    budget=0;light.WarmMaps52();budget=1;
    NerfCacheBudget::bytes=100;light.WarmMaps52();NerfCacheBudget::bytes=32000000;
    assert(light.warmed52.empty());
    model.LightMap.push_back({0,8,8,33});
    model.Surfaces.push_back({1});
    model.Nodes[1].Surf=1;
    light.WarmMaps52();
    assert(light.warmed52.size()==1);
    puts("Warm lightmap admission, time and memory limits, stale stamps, coordinates and single consumption passed");
}
