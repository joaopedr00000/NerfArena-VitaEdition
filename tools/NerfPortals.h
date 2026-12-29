#pragma once
#include "VitaConfig.h"
#include "VitaLevelEpoch.h"
#include "Packages/Engine/Actors/NavigationPoint/UTeleporter.h"
#include "Packages/Engine/Resources/Level/ULevel.h"
#include <vector>
#include <cmath>

namespace NerfPortals {
// Supplement the map's original material with two broken, counter-rotating
// rings. World coordinates keep occlusion in the normal 3D depth test.
inline void Draw(RenderDevice* device, SceneNode* frame, vec3 eye, const Coords& view) {
    static const bool enabled = VitaConfigInt("portal_fx",1)!=0;
    if (!enabled || !engine->Level || !engine->LevelInfo) return;
    static ULevel* last=nullptr;
    static int epoch=-1, version=-1;
    static std::vector<size_t> indices;
    auto& actors=engine->Level->Actors;
    static float scannedAt=-1.f;
    const float now=engine->LevelInfo->TimeSeconds();
    if (last!=engine->Level || epoch!=vitaLevelEpoch || now<scannedAt ||
        (version!=vitaActorsVersion && now-scannedAt>=.25f)) {
        scannedAt=now;
        indices.clear();
        for (size_t i=0;i<actors.size();++i) {
            auto* a=actors[i];
            if (a && UObject::TryCast<UTeleporter>(a)) indices.push_back(i);
        }
        last=engine->Level;
        epoch=vitaLevelEpoch;
        version=vitaActorsVersion;
    }
    for (size_t i:indices) {
        if (i>=actors.size() || !actors[i]) continue;
        auto* gate=UObject::TryCast<UTeleporter>(actors[i]);
        if (!gate || gate->bDeleteMe() || !gate->bEnabled()) continue;
        vec3 center=gate->Location();
        vec3 delta=center-eye;
        const float depth=dot(delta,view.XAxis);
        if (dot(delta,delta)>1400.f*1400.f || depth<12.f) continue;
        float radius=std::clamp(gate->CollisionRadius()*.66f,16.f,48.f);
        TextureInfo white{};
        white.CacheID=UINT64_MAX;
        white.USize=white.VSize=1;
        white.UScale=white.VScale=1.f;
        GouraudVertex verts[24*6]{};
        const float time=engine->LevelInfo->TimeSeconds();
        // Fade as the camera enters the gate. Reuse the ring buffer.
        if(depth<900.f){
            const float pulse=.85f+.15f*std::sin(time*5.f);
            const float fade=std::clamp((depth-12.f)/48.f,0.f,1.f)*
                std::clamp((900.f-depth)/200.f,0.f,1.f);
            const vec3 right=view.YAxis*(radius*pulse);
            const vec3 up=view.ZAxis*(radius*1.55f);
            vec3 prev=right;
            int n=0;
            for(int i=1;i<=16;++i){
                float a=i*.39269908f;
                vec3 next=right*std::cos(a)+up*std::sin(a);
                verts[n].Point=center;
                verts[n].Light=vec3(.02f,.64f,.76f)*(pulse*fade);
                verts[n++].Alpha=1.f;
                for(vec3 edge:{prev,next}){
                    verts[n].Point=center+edge;
                    verts[n].Light=vec3(0.f,.03f,.12f)*fade;
                    verts[n++].Alpha=1.f;
                }
                prev=next;
            }
            device->DrawGouraudTriangles(frame,white,verts,n/3,PF_Translucent|PF_TwoSided|PF_Unlit);
        }
        for(int ring=0;ring<2;++ring) {
            const float angle=(ring ? -1.4f : .85f)*time;
            const float r=radius*(ring ? .72f : 1.f);
            const vec3 color=ring ? vec3(.08f,.62f,.40f) : vec3(.08f,.35f,.76f);
            int n=0;
            auto axis=[&](float a) { return view.YAxis*std::cos(a)+view.ZAxis*std::sin(a); };
            vec3 a=axis(angle);
            for(int s=0;s<24;++s) {
                vec3 b=axis(angle+float(s+1)*.26179939f);
                if ((s+ring)%6!=5) {
                    for(vec3 offset : {a*r,b*r,b*(r*.91f),a*r,b*(r*.91f),a*(r*.91f)}) {
                        verts[n].Point=center+offset;
                        verts[n].Light=color;
                        verts[n++].Alpha=1.f;
                    }
                }
                a=b;
            }
            device->DrawGouraudTriangles(frame,white,verts,n/3,PF_Translucent|PF_TwoSided|PF_Unlit);
        }
    }
}
}
