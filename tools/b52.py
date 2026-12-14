"""B52. Reduce blocked movement, static BSP probes and first-use lighting stalls."""
from pathlib import Path
import shutil
import sys
from cortex_a9 import edit, once


def collision(e, v):
    core = e / "Packages/Engine"
    actors = core / "Actors"
    top = e / "Collision/TopLevel"
    bottom = e / "Collision/BottomLevel"
    model = core / "Resources/Level"
    shutil.copyfile(Path(__file__).with_name("sweep52.h"), v / "sweep52.h")
    # Only the level's loaded BSP is immutable. Mover traces always run live.
    edit(model/"UModel.h","Array<BspNode> Nodes;","uint32_t sweepSerial=0;\n\tArray<BspNode> Nodes;")
    edit(model/"UModel.cpp",'#include "UModel.h"','#include "UModel.h"\n#include <atomic>')
    edit(model/"UModel.cpp","UPrimitive::Load(stream);","""UPrimitive::Load(stream);
    static std::atomic<uint32_t> serial{1};
    sweepSerial=serial.fetch_add(1,std::memory_order_relaxed);""")

    # A movement trace can never block on, bump or touch its own actor.
    sig="Trace(const vec3& from, const vec3& to, float height, float radius, bool traceActors, bool traceWorld, bool visibilityOnly"
    for unit in ("CollisionSystem","TraceTest"):
        edit(top/(unit+".h"),sig+")",sig+", UActor* ignore=nullptr)")
        edit(top/(unit+".cpp"),sig+")",sig+", UActor* ignore)")
    edit(top/"CollisionSystem.cpp","return trace.Trace(from, to, height, radius, traceActors, traceWorld, visibilityOnly);",
         "return trace.Trace(from, to, height, radius, traceActors, traceWorld, visibilityOnly, ignore);")
    for start in ("origin","Location()"):
        call=f"XLevel()->Collision.Trace({start}, {start} + delta, CollisionHeight(), CollisionRadius(), bCollideActors(), bCollideWorld(), false"
        edit(actors/"UActor_Phys.cpp",call+");",call+", this);")

    p=top/"TraceTest.cpp"
    s=once(p.read_text(),'#include "NerfReachBatch.h"','#include "NerfReachBatch.h"\n#include "sweep52.h"')
    a=s.index("    struct StaticEntry {")
    b=s.index("    const bool worthDispatch=",a)
    s=s[:a]+"""    static NerfSweep52::Cache cache;
    static const bool useCache=VitaConfigInt("nav_world_cache",1)!=0;
    static const bool persistent=VitaConfigInt("world_sweep_reuse",1)!=0;
    static const unsigned slots=unsigned(std::clamp(VitaConfigInt("nav_world_cache_slots",4096),128,8192));
    const auto scan=NerfReachBatch::SweepScope();
    NerfSweep52::Entry* entry=nullptr;
    NerfSweep52::Key key{};
    bool cacheHit=false;
    if(useCache && traceWorld && world.compact && world.owner && world.model &&
       world.model->sweepSerial && (radius!=0 || height!=0) && (persistent || scan)) {
        if(!cache.attempted) {
            cache.attempted=true;
            if(NerfCacheBudget::CanAllocate(slots*sizeof(NerfSweep52::Entry))) {
                try {cache.entries.resize(slots);}catch(...){}
            }
        }
        key=NerfSweep52::MakeKey(world.model->sweepSerial,vitaLevelEpoch,
            persistent ? 0 : scan,from,to,height,radius,visibilityOnly);
        entry=cache.probe(key,cacheHit);
        if(cacheHit)cacheHit=NerfSweep52::restore(*entry,*world.model,world.owner,world.hits);
        if(scan) {
            ++NerfReachBatch::stats.sweepQueries;
            NerfReachBatch::stats.sweepHits+=cacheHit;
            ++NerfNavDetail::counts.staticSweeps;
            NerfNavDetail::counts.staticHits+=cacheHit;
        } else {
            ++NerfFrameMetrics::worldQueries;
            NerfFrameMetrics::worldHits+=cacheHit;
        }
    }
"""+s[b:]
    a=s.index("            if(!cacheHit && entry &&")
    b=s.index("            if(world.measure",a)
    s=s[:a]+"""            if(!cacheHit && entry)
                NerfSweep52::save(*entry,key,*world.model,world.owner,world.hits);
"""+s[b:]
    # Avoid the expensive double precision cylinder test for candidates
    # separated along any axis. The grid and actor order are unchanged.
    s=once(s,"const bool dispatched=join.active;", """const bool dispatched=join.active;
    static const bool boundsOn=VitaConfigInt("sweep_actor_bounds",1)!=0;
    const bool filter=boundsOn && ignore && !engine->LaunchInfo.IsKnowWonder() &&
                      height>0 && radius>0;
    const NerfSweep52::Bounds<vec3> swept(from,to,height,radius);""")
    s=once(s,"TraceActor(actor, origin, tmin, direction, tmax, dheight, dradius, traceActors, traceWorld, visibilityOnly, hits);",
           """if(actor==ignore)continue;
                            if(filter && !actor->Brush() && swept.outside(actor->Location(),actor->CollisionHeight(),actor->CollisionRadius()) &&
                               !UObject::TryCast<UMover>(actor)) {
                                ++NerfFrameMetrics::culledCylinders;
                                continue;
                            }
                            TraceActor(actor, origin, tmin, direction, tmax, dheight, dradius, traceActors, traceWorld, visibilityOnly, hits);""")
    p.write_text(s)

    # Fast rejection before the six double-precision clip planes. Allow
    # the original 0.1 unit HitFraction bias even past the sweep endpoint.
    p=bottom/"TraceAABBModel.cpp"
    s=once(p.read_text(),"const dvec3 target = origin + dirNormalized * tmax;", """const dvec3 target = origin + dirNormalized * tmax;
    const dvec3 pad=extents+dvec3(0.25);
    const dvec3 lower= dvec3(std::min(origin.x,target.x),std::min(origin.y,target.y),std::min(origin.z,target.z))-pad;
    const dvec3 upper= dvec3(std::max(origin.x,target.x),std::max(origin.y,target.y),std::max(origin.z,target.z))+pad;
    const bool unitDir=std::abs(dirNormalized.x)<=1.0 && std::abs(dirNormalized.y)<=1.0 && std::abs(dirNormalized.z)<=1.0;""")
    s=once(s,"if (cursor.ClipBoxPlanes(bbox))", """if ((!unitDir || !(bbox.min.x>upper.x || bbox.max.x<lower.x ||
                bbox.min.y>upper.y || bbox.max.y<lower.y || bbox.min.z>upper.z || bbox.max.z<lower.z)) &&
                cursor.ClipBoxPlanes(bbox))""")
    p.write_text(s)

    # Keep the last three body/foot/head BSP leaves for this actor. Resolve
    # zone actors live so replacing a zone never returns an old UObject.
    edit(actors/"UActor.h","PointRegion FindRegion(const vec3& offset = vec3(0.0f));",
         """PointRegion FindRegion(const vec3& offset = vec3(0.0f));
    struct RegionMemo52 {
        vec3 point{};
        int leaf=0;
        uint32_t serial=0;
        uint8_t zone=0;
    } regions52[3];""")
    edit(actors/"UActor_Zone.cpp",'#include "UActor.h"','#include "UActor.h"\n#include "NerfFrameMetrics.h"')
    edit(actors/"UActor_Zone.cpp","return XLevel()->Model->FindRegion(Location() + offset, Level());",
         """auto* model=XLevel()->Model;
    const vec3 point=Location()+offset;
    static const bool enabled=VitaConfigInt("region_reuse",1)!=0;
    if(!enabled || !model->sweepSerial || model->Nodes.empty()) return model->FindRegion(point,Level());
    auto& m=regions52[offset.z==0.f ? 0 : (offset.z<0.f ? 1 : 2)];
    if(m.serial==model->sweepSerial && m.point==point) {
        ++NerfFrameMetrics::regionHits;
        return {engine->GetZoneActor(m.zone),m.leaf,m.zone};
    }
    const auto region=model->FindRegion(point,Level());
    m={point,region.BspLeaf,model->sweepSerial,region.ZoneNumber};
    return region;""")
    # A bot pressed against the same static wall can spend five passes
    # repeating step-up/slide/floor with the full substep still unconsumed.
    p=actors/"UActor_PhysWalking.cpp"
    s=once(p.read_text(),'#include "UActor.h"', '#include "UActor.h"\n#include "NerfFrameMetrics.h"\n#include "sweep52.h"')
    a=s.index("void UActor::TickWalking(")
    head,s=s[:a],s[a:]
    s=once(s,"if (length(vel) > 0)", """static const bool stopBlocked=VitaConfigInt("walk_retry_guard",1)!=0;
    const bool guard=stopBlocked && !player && engine->LaunchInfo.IsNerfArenaBlast();
    NerfSweep52::Retry<BspNode> retry;
    if (length(vel) > 0)""")
    s=once(s,"vec3 moveDelta = vel * timeLeft;", """const vec3 start=Location();
            const float remaining=timeLeft;
            vec3 moveDelta = vel * timeLeft;""")
    s=once(s,"CollisionHit hit = TryMove(moveDelta);", """CollisionHit hit = TryMove(moveDelta);
            BspNode* wall=guard && hit.Fraction==0 && hit.Actor==Level() ? hit.Node : nullptr;
            const vec3 beforeVelocity=Velocity(),beforeAccel=Acceleration();
            const vec3 goal=wall ? pawn->Destination() : vec3(0.f);
            UActor* target=wall ? pawn->MoveTarget() : nullptr;""")
    s=once(s,"hit = TryMove(moveDelta);\n\t\t\t\ttimeLeft", """hit = TryMove(moveDelta);
                if(hit.Actor!=Level() || hit.Fraction!=0) wall=nullptr;
                timeLeft""")
    s=once(s,"hit = TryMove(alignedDelta);\n\t\t\t\t\t\ttimeLeft", """hit = TryMove(alignedDelta);
                        if(hit.Actor!=Level() || hit.Fraction!=0) wall=nullptr;
                        timeLeft""")
    s=once(s,"if (ShouldAbortJumping(pawn, oldPosition, stepDownDelta))\n\t\t\t\treturn;\n\t\t}",
           """if (ShouldAbortJumping(pawn, oldPosition, stepDownDelta))
                return;
            if (guard && retry.stop(wall,wall && timeLeft==remaining && Location()==start &&
                !ShouldAbortMovementTick(PHYS_Walking) && !bJustTeleported() &&
                ActorBase()==Level() && BasedActors.empty() && Velocity()==beforeVelocity &&
                Acceleration()==beforeAccel && pawn->Destination()==goal && pawn->MoveTarget()==target)) {
                NerfFrameMetrics::walkRetries+=4-iteration;
                break;
            }
        }""")
    p.write_text(head+s)


def metrics(v):
    p=v/"NerfFrameMetrics.h"
    s=once(p.read_text(),"inline void ReportRender()", """inline unsigned worldQueries=0,worldHits=0,regionHits=0,culledCylinders=0,walkRetries=0,warmHits=0;
inline void ReportRender()""")
    p.write_text(once(s,'NerfSessionLog::Write("PLAYER_COST",line);','''NerfSessionLog::Write("PLAYER_COST",line);
    std::snprintf(line,sizeof(line),"frame=%llu n=120 world_queries=%u world_hits=%u region_hits=%u cylinder_skips=%u walk_retries_saved=%u warm_hits=%u",
        U(frame),worldQueries,worldHits,regionHits,culledCylinders,walkRetries,warmHits);
    NerfSessionLog::Write("ENGINE_COST",line);
    worldQueries=worldHits=regionHits=culledCylinders=walkRetries=warmHits=0;'''))


def lighting(e,v):
    # Warm only constant light contributions. Separate staging until a real
    # draw needs the texture, so first upload always receives bRealtimeChanged.
    light=e/"Light"
    edit(light/"LightSystem.h","LightmapBuilder Builder;", """LightmapBuilder Builder;
    struct WarmMap52 {
        Array<vec3> colors;
        int stamp=-100;
        Coords coords;
    };
    std::unordered_map<uint64_t,WarmMap52,VitaHash64> warmed52;
    void WarmMaps52();""")
    edit(light/"LightSystem.cpp","engine->Level->Light.fogtextures.clear();",
         "engine->Level->Light.fogtextures.clear();\n    warmed52.clear();")
    edit(light/"LightSystem.cpp","engine->Level->Light.FogBalls.push_back(light);\n\t}",
         "engine->Level->Light.FogBalls.push_back(light);\n\t}\n    WarmMaps52();")
    p=light/"LightSystem_Light.cpp"
    s=once(p.read_text(),'#include "LightSystem.h"', '#include "LightSystem.h"\n#include "NerfCacheBudget.h"')
    s=once(s,"TextureInfo LightSystem::GetLevelLightmap(", Path(__file__).with_name("warm52.inc").read_text()+
           "\nTextureInfo LightSystem::GetLevelLightmap(")
    s=once(s,"if (dynamicMover)\n\t\t{\n\t\t\tBuilder.SetAmbientLight(zoneActor);",
           """if(!dynamicMover && model==engine->Level->Model && !warmed52.empty() &&
           lmtexture->StaticLightColors.empty()) {
            auto it=warmed52.find(cacheID);
            if(it!=warmed52.end()) {
                auto& warm=it->second;
                if(warm.stamp==lastStaticUpdate && warm.colors.size()==vitaTexels &&
                   vitaSameBits(warm.coords.Origin,coords.Origin) && vitaSameBits(warm.coords.XAxis,coords.XAxis) &&
                   vitaSameBits(warm.coords.YAxis,coords.YAxis) && vitaSameBits(warm.coords.ZAxis,coords.ZAxis)) {
                    lmtexture->StaticLightColors.swap(warm.colors);
                    lmtexture->LastStaticUpdate=lastStaticUpdate;
                    ++NerfFrameMetrics::warmHits;
                }
                warmed52.erase(it);
            }
        }
        if (dynamicMover)
        {
            Builder.SetAmbientLight(zoneActor);""")
    p.write_text(s)


def main(root):
    e=root/"src/engine/SurrealEngine"
    v=root/"vita"
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        s=p.read_text()
        if "B51" not in s: raise RuntimeError(name)
        p.write_text(s.replace("B51-Engine","B52-Physics").replace("B51","B52"))
    edit(v/"vita_main.cpp","NerfObsolete(item.d_name,51)","NerfObsolete(item.d_name,52)")
    edit(v/"CMakeLists.txt",'"00.51"','"00.52"')
    edit(v/"render.cfg","nav_world_cache_slots=1024","nav_world_cache_slots=4096")
    with (v/"render.cfg").open("a") as f:
        f.write("\nworld_sweep_reuse=1\nsweep_actor_bounds=1\nwalk_retry_guard=1\nregion_reuse=1\nclip_pairs=1\nlight_warm_ms=1200\n")
    edit(v/"NerfClipOptions.h","struct NerfClipOptions {",
         'struct NerfClipOptions {\n    bool pairs=VitaConfigInt("clip_pairs",1)!=0;')
    clip="if ((int)VitaLineMin.size() < ViewportHeight)"
    edit(v/"VitaClipperPolygon.h",clip,Path(__file__).with_name("clip52.inc").read_text()+"\n    "+clip)
    metrics(v)
    collision(e,v)
    lighting(e,v)


if __name__=="__main__":
    main(Path(sys.argv[1]))
