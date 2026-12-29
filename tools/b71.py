"""Apply to a prepared B70 tree. Produce the engine diff alongside the local build."""
from pathlib import Path
from difflib import unified_diff
import shutil,re,sys
tools=Path(__file__).resolve().parent
root=tools.parent/'work/flipendo'
old=root if '--prepared' in sys.argv else root.parents[2]/'B70-ajustes/work/flipendo'
vita=root/'vita'
for src,dest in [('Art71.h','Art71.h'),('Fx71.h','Fx71.h'),('Portal71.h','NerfPortals.h'),('NerfGameplay.h','NerfGameplay.h')]:
    shutil.copyfile(tools/src,vita/dest)
patch=[]
def change(file,fn):
    rel=Path('src/engine/SurrealEngine')/file
    s=(old/rel).read_text()
    t=fn(s)
    assert s!=t
    (root/rel).write_text(t)
    patch.extend(unified_diff(s.splitlines(True),t.splitlines(True),'a/'+str(rel),'b/'+str(rel)))
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
choices=[-1,0,1,2,-1,3,4,5,6,7,-1]
def canvas(s):
    s=once(s,'static const bool reticlesOn =','''if(engine->LevelInfo && Fx71::flashUntil>0.f && !engine->viewport->Actor()->bShowMenu())
            Fx71::flash(Device,Canvas.Frame,engine->LevelInfo->TimeSeconds());
        static const bool reticlesOn =''')
    s=once(s,'#include "NerfGameplay.h"','#include "NerfGameplay.h"\n#include "Fx71.h"')
    s=re.sub(r'VitaConfigInt\("reticle_(\d+)", \d\)',lambda m:f'VitaConfigInt("reticle_{m[1]}", {choices[int(m[1])]})',s)
    a=s.index('const int slot = active')
    b=s.index('do { NerfFrameMetrics::Scope cost',a)
    s=s[:a]+'''const int slot = active ? Fx71::slot(weapon) : 0;
        const int pattern=choices[slot];
        const int saved=active ? hud->Crosshair() : -1;
        const bool draw=active && saved>=0 && saved!=6 && saved!=255 && pattern>=0 && pattern<=8;
        Fx71::replacing=draw;
        '''+s[b:]
    s=once(s,'if (active && player->myHUD() == hud) hud->Crosshair() = saved;', '''Fx71::replacing=false;
        if(draw && player==engine->viewport->Actor() && player->myHUD()==hud && player->Weapon()==weapon)
            Fx71::aim(Device,Canvas.Frame,pattern);''')
    return s.replace('weapon_raise_ms",120','weapon_raise_ms",200')
change('Render/RenderCanvas.cpp',canvas)
def move(s):
    s=once(s,'const bool ramp70=chute70 && velocity.z<=0.f &&\n        NerfGameplay::approach(pos70.x,pos70.y,pos70.z,Region().ZoneNumber);','''const bool ramp70=chute70 && velocity.z<=0.f &&
        (NerfGameplay::approach(pos70.x,pos70.y,pos70.z,Region().ZoneNumber) ||
         NerfGameplay::downhill(pos70.y,gravityVector.y,velocity.y));''')
    s=once(s,'newVelocity.y=NerfGameplay::glide(velocity.y,elapsed,cap70);','''newVelocity.y=std::min(cap70,std::max(newVelocity.y,NerfGameplay::glide(velocity.y,elapsed,cap70)));''')
    s=s[:s.index('}else if(chute70 && velocity.z<=0.f')]+s[s.index('}else if(chute70 && zone->ZoneGroundFriction()'):]
    s=once(s,'const bool sliding=exit62 && slidePawn59 && slide59.recent() &&','const bool sliding=exit62 && slidePawn59 && (slide59.recent() || ramp70) &&')
    s=once(s,'if(ramp70 && floor==Level() && normal.z>.7f && velocity.z<0.f){','if(ramp70 && slide59.recent() && floor==Level() && normal.z>.7f && velocity.z<0.f){')
    s=once(s,'if(velocity.z!=before)NerfSessionLog','static const bool logSlide=VitaConfigInt("slide_trace",0)!=0;\n            if(logSlide && velocity.z!=before)NerfSessionLog')
    s=once(s,'const vec3 slope62=hit.Normal;', '''const vec3 slope62=hit.Normal;
                        const bool glide71=ramp70 && hit.Actor==Level();
                        if(glide71 && slope62.z>.15f && slope62.y>0.f){
                            // Keep speed along the downhill tangent; avoid pushing into the floor.
                            const float speed=NerfGameplay::tangentSpeed(alignedDelta.y,alignedDelta.z,timeLeft,newVelocity.y,cap70);
                            alignedDelta.y=slope62.z*speed*timeLeft;
                            alignedDelta.z=-slope62.y*speed*timeLeft;
                            alignedDelta-=slope62*dot(alignedDelta,slope62);
                        }''')
    a=s.index('// At the side seam')
    b=s.index('if (hit.Fraction < 1.0f && hit.Normal.z > 0.7071f)',a)
    s=s[:a]+'''// Spend the unused time along the crease between wall and ramp.
                        if(glide71 && hit.Actor==Level() && hit.Fraction<1.f && hit.Normal.z<.7071f){
                            const vec3 second=hit.Normal;
                            vec3 edge=cross(slope62,second);
                            const float length2=dot(edge,edge);
                            const float left=1.f-hit.Fraction;
                            if(length2>.0001f && edge.y*edge.y>.01f*length2){
                                edge*=((edge.y<0.f?-1.f:1.f)/std::sqrt(length2));
                                const float dist=std::min(cap70*timeLeft,std::max(dot(alignedDelta,edge),320.f*timeLeft));
                                timeLeft*=left;
                                hit=TryMove(edge*(dist*left)+(slope62+second)*.25f);
                                if(ShouldAbortMovementTick(PHYS_Falling)||bJustTeleported()) return;
                            }else if(hit.Fraction<.01f && dot(Location()-start62,Location()-start62)<.01f){
                                const float dx=std::clamp(-560.f-pos70.x,-360.f*timeLeft,360.f*timeLeft);
                                hit=TryMove(vec3(dx,180.f*timeLeft,0.f)+(second+slope62)*.35f);
                                if(ShouldAbortMovementTick(PHYS_Falling)||bJustTeleported()) return;
                            }
                        }
                        '''+s[b:]
    return s
actors='Packages/Engine/Actors/UActor_Phys'
change(actors+'Falling.cpp',move)
def walking(s):
    head,s=s.split('void UActor::TickWalking(',1)
    s=once(s,'if(chute70 && (NerfGameplay::approach','const bool slide71=chute70 && (NerfGameplay::approach')
    s=once(s,'zone->ZoneGravity().y>0.f))){','zone->ZoneGravity().y>0.f));\n    if(slide71){')
    s=once(s,'CollisionHit hit = TryMove(moveDelta);','''CollisionHit hit = TryMove(moveDelta);
            if(slide71 && (ShouldAbortMovementTick(PHYS_Walking)||bJustTeleported()))return;''')
    s=once(s,'TryMove(stepUpDelta);','''TryMove(stepUpDelta);
                if(slide71 && (ShouldAbortMovementTick(PHYS_Walking)||bJustTeleported()))return;''')
    s=once(s,'hit = TryMove(moveDelta);\n                if(hit.Actor','''hit = TryMove(moveDelta);
                if(slide71 && (ShouldAbortMovementTick(PHYS_Walking)||bJustTeleported()))return;
                if(hit.Actor''')
    return head+'void UActor::TickWalking('+once(s,'RecomputeVelocityFromDisplacement(elapsed);','''const float incoming71=Velocity().y;
    RecomputeVelocityFromDisplacement(elapsed);
    if(slide71 && Velocity().y>0.f)Velocity().y=std::max(Velocity().y,incoming71);''')
change(actors+'Walking.cpp',walking)
def flying(s):
    return once(s,'if(launch70) Velocity()=normalize(Velocity())*cap70;', '''if(launch70){
        const float speed=length(Velocity());
        const float target=std::min(cap70,std::max(320.f,speed)+500.f*elapsed);
        Velocity()=normalize(Velocity())*target;
    }''')
change(actors+'Flying.cpp',flying)
(tools/'engine71.patch').write_text(''.join(patch))
p=vita/'VitaRenderDevice.cpp'
s=(old/'vita'/p.name).read_text().replace('B70','B71')
s=once(s,'void VitaRenderDevice::DrawTile(SceneNode* Frame,','namespace Fx71 { bool replacing=false; }\nvoid VitaRenderDevice::DrawTile(SceneNode* Frame,')
s=once(s,'const float fw=haveFrame?frameX:width, fh=haveFrame?frameY:height;', '''const float fw=haveFrame?frameX:width, fh=haveFrame?frameY:height;
    // Suppress only the small, centred HUD sprite during weapon PostRender.
    if(Fx71::replacing && XL>=8 && XL<=fh*.23f && std::abs(XL-YL)<3.f &&
       std::abs(X+XL*.5f-fw*.5f)<fw*.022f && std::abs(Y+YL*.5f-fh*.5f)<fh*.035f &&
       (PolyFlags&(PF_Translucent|PF_Masked|PF_Highlighted)))return;''')
# Compare quantized pixels while converting. No extra pass over a scratch buffer.
s=once(s,'static void VitaFloatsToBytes(const float* in, uint8_t* out, size_t n)\n{','''template<bool compare=false>
static bool VitaFloatsToBytes(const float* in, uint8_t* out, size_t n)
{
    uint8x8_t diff=vdup_n_u8(0);
    bool changed=false;''')
s=once(s,'vst1_u8(out + i, vmovn_u16(w));','''const auto bytes=vmovn_u16(w);
        if constexpr(compare)diff=vorr_u8(diff,veor_u8(bytes,vld1_u8(out+i)));
        vst1_u8(out+i,bytes);''')
s=once(s,'out[i] = (uint8_t)(v * 255.0f + 0.5f);\n\t}\n}', '''const auto byte=(uint8_t)(v * 255.0f + 0.5f);
        if constexpr(compare) changed|=out[i]!=byte;
        out[i]=byte;
    }
    if constexpr(compare)return changed || vget_lane_u64(vreinterpret_u64_u8(diff),0)!=0;
    return true;
}''')
s=once(s,'static void VitaFrameShown(', 'static bool atlasVerified71=false;\nstatic void VitaFrameShown(')
s=once(s,'size_t differ = 0;', '''size_t differ = 0;
        // Exercise equal input, changed vector lane and non-vector tail at startup.
        auto probe=fast;
        atlasVerified71=!VitaFloatsToBytes<true>(in.data(),probe.data(),in.size());
        probe[9]^=1;
        atlasVerified71 &= VitaFloatsToBytes<true>(in.data(),probe.data(),in.size()) && probe==fast;
        probe.back()^=1;
        atlasVerified71 &= VitaFloatsToBytes<true>(in.data(),probe.data(),in.size()) && probe==fast;
        LogMessage(atlasVerified71?"ATLAS71 parity OK":"ATLAS71 fallback");''')
s=once(s,'alignas(16) static uint8_t scratch[4096 * 4];','static const bool fused=atlasVerified71 && VitaConfigInt("atlas_fused",1)!=0;')
s=once(s,'count <= sizeof(scratch) / 4) {','count <= 4096) {\n            if(fused) changed=VitaFloatsToBytes<true>((const float*)mip.Data.data(),lightmap.rgba.data(),count*4);\n            else {\n            alignas(16) static uint8_t scratch[4096*4];')
s=once(s,'else ++NerfFrameMetrics::atlasSaved;','}\n            if(!changed) ++NerfFrameMetrics::atlasSaved;')
p.write_text(s)
p=vita/'render.cfg'
s=(old/'vita'/p.name).read_text()
s=re.sub(r'reticle_(\d+)=\d',lambda m:f'reticle_{m[1]}={choices[int(m[1])]}',s)
p.write_text(s.replace('weapon_raise_ms=120','weapon_raise_ms=200').replace('slow_frame_detail=1','slow_frame_detail=0').replace('cleanup_old_logs=1','cleanup_old_logs=0').rstrip()+'\natlas_fused=1\n')
for name in ['CMakeLists.txt','vita_main.cpp','NerfSessionLog.h','VitaConfig.h']:
    p=vita/name
    s=p.read_bytes()
    t=s.replace(b'00.70"',b'00.71"').replace(b'B70',b'B71')
    if s!=t:p.write_bytes(t)
