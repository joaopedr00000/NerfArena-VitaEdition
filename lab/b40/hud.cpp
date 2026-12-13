// Use the engine's own NameString and both native entry points. Package
// lookup records its arguments and switches object identity on each call.
#include <array>
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
template<class T> using Array = std::vector<T>;
#include "Package/NameString.h"
Array<std::string> NameString::Names;
std::unordered_map<std::string,int> NameString::CompareStringToIndex;
std::unordered_map<std::string,std::pair<int,int>> NameString::SpellStringToIndex;
struct UObject { NameString Name; };
struct NObject {
    static void DynamicLoadObject(const std::string&,UObject*,std::optional<bool>,UObject*&);
    static void DynamicLoadObject_219(const std::string&,UObject*,UObject*&);
};
namespace NerfFrameMetrics { unsigned nameHits=0; }
namespace NerfHudWarm { bool active=false; }
int VitaConfigInt(const char*,int n){return n;}
int messages=0;
void LogMessage(const std::string&){++messages;}
struct Packages {
    UObject objects[2]={{"A"},{"B"}};
    int calls=0;
    NameString package,lookup,cls;
    Packages* GetPackage(const NameString& name){
        package=name;
        if(name=="Throws")throw std::runtime_error("missing");
        return this;
    }
    UObject* GetUObject(const NameString& kind,const NameString& name) {
        lookup=name;
        cls=kind;
        if(name=="missing")return nullptr;
        return &objects[++calls%2];
    }
} live;
struct Engine { Packages* packages; } instance{&live};
Engine* engine=&instance;
#include "HostHUD.h"

int main(){
    UObject tex{"Texture"},font{"Font"};
    UObject* out=nullptr;
    for(int i=0;i<3000;++i) {
        NerfHudWarm::active=i>=200;
        auto path=std::string(i%5?"NerfRes.":"Other.")+"Group.Sub.Icon"+std::to_string(i%197);
        auto* kind=i%2?&tex:&font;
        int before=live.calls;
        NObject::DynamicLoadObject(path,kind,std::nullopt,out);
        assert(live.calls==before+1 && out==&live.objects[live.calls%2]);
        assert(live.package.ToString()==path.substr(0,path.find('.')));
        assert(live.cls==kind->Name && live.lookup.ToString()==path.substr(path.rfind('.')+1));
        auto* previous=out;
        NObject::DynamicLoadObject_219(path,kind,out);
        assert(live.calls==before+2 && out!=previous);
        if(!NerfHudWarm::active) assert(!NerfFrameMetrics::nameHits);
    }
    assert(!messages && NerfFrameMetrics::nameHits>=2240);
    NObject::DynamicLoadObject("NerfRes.missing",&tex,true,out);
    assert(!out && messages==0);
    NObject::DynamicLoadObject_219("NerfRes.missing",&tex,out);
    NObject::DynamicLoadObject_219("Throws.Asset",&tex,out);
    NObject::DynamicLoadObject_219("Malformed",&tex,out);
    assert(!out && messages==3);
    std::puts("6000 live HUD lookups, nested names, class changes and missing assets passed");
}
