#pragma once
#include <cstring>
#include "Packages/Core/UClass.h"
#include "Packages/Engine/Resources/Level/UModel.h"
#include "Packages/Engine/Actors/Inventory/UWeapon.h"
#include "Packages/Engine/Resources/Textures/UBitmap.h"
#include "RenderDevice/RenderDevice.h"
#include "NerfSessionLog.h"
#include "Art71.h"
namespace Fx71 {
// One static texture per frame. Cache IDs outside the range of Vita pointers.
inline TextureInfo image(int id) {
    static UnrealMipmap maps[17];
    auto& m=maps[id];
    const bool gate=id>=9;
    if(m.Data.empty()){
        m.Width=gate?64:32;
        m.Height=gate?128:32;
        m.UBits=gate?6:5;
        m.VBits=gate?7:5;
        const int count=m.Width*m.Height;
        m.Data.resize(count*3);
        if(gate) std::memcpy(m.Data.data(),gate71+(id-9)*count*3,count*3);
        else for(int j=0;j<count;++j){
            const unsigned v=aim71[id*count+j];
            m.Data[3*j]=v/10;
            m.Data[3*j+1]=v;
            m.Data[3*j+2]=v/6;
        }
    }
    TextureInfo t{};
    t.CacheID=0x17100000000ULL+id;
    t.USize=m.Width;t.VSize=m.Height;t.Mips=&m;t.NumMips=1;
    t.Format=TextureFormat::RGB8;
    return t;
}
extern bool replacing;
inline float flashUntil=-1.f;
inline void flash(RenderDevice* device,SceneNode& frame,float now){
    const float left=flashUntil-now;
    if(left<=0.f || left>.201f)return;
    auto tex=image(9+(int(now*15.f)&7));
    device->DrawTile(&frame,tex,0,0,frame.FX,frame.FY,1,32,62,64,1,
        vec4(.12f,.28f,.78f,1.f)*(left*5.f),vec4(0.f),PF_Translucent|PF_TwoSided);
}
inline int slot(UWeapon* w){
    static const char* classes[]={"SShot","Ballzoka","Turbofir","Scatter","MightyMo","Pulsator","TripleShot","Hyperst","Sidewind","Whomper"};
    static UClass* last=nullptr;
    static int known=0;
    if(last!=w->Class){
        last=w->Class;
        known=0;
        for(int i=0;i<10;++i)if(last->Name==classes[i]){known=i+1;break;}
    }
    return known;
}
inline void aim(RenderDevice* device,SceneNode& frame,int id){
    auto tex=image(id);
    const float size=std::round(frame.FY*32.f/360.f);
    device->DrawTile(&frame,tex,frame.FX2-size*.5f,frame.FY2-size*.5f,size,size,
        0,0,32,32,1,vec4(1.f),vec4(0.f),PF_Translucent|PF_TwoSided);
}
}
