#pragma once
#include <algorithm>
#include <cmath>
#include <string>
namespace NerfGameplay59 {
inline bool SecretShot(const std::string& name) {
    std::string key;
    for(unsigned char c:name) {
        if(c>='A' && c<='Z') c+=32;
        if((c>='a' && c<='z') || (c>='0' && c<='9'))key+=char(c);
    }
    return key.find("secretshot")!=std::string::npos;
}
struct Slide {
    float age=1.f, impact=0.f;
    void clear(){age=1.f;impact=0.f;}
    void tick(float dt){age=std::min(1.f,age+std::max(0.f,dt));}
    void contact(float nz,float inward,float vz){
        // Steep upward-facing slope, descending with low normal impact.
        // A hard impact must invalidate a previous sliding contact.
        if(nz>=.2f && nz<.7071f && vz<0.f && inward>=0.f && inward<=250.f){
            age=0.f;impact=inward;
        } else clear();
    }
    bool recent() const {return age<=.075f;}
    float landingZ(float z) const {
        return recent() && z<0.f ? std::max(z,-impact) : z;
    }
};
template<class V> bool ForwardConvergence(const V& start,const V& target,const V& view,V& result){
    const V d=target-start;
    const float len2=d.x*d.x+d.y*d.y+d.z*d.z;
    const float ahead=d.x*view.x+d.y*view.y+d.z*view.z;
    if(!std::isfinite(len2) || !std::isfinite(ahead) || len2<=1.f || ahead<=1.f)return false;
    result=d;return true;
}
}
