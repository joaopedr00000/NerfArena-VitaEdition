#pragma once
#include <algorithm>
#include <cstring>
#include <cstddef>
#include <type_traits>
#include <cstdint>
#ifdef __vita__
#include "VitaJobs.h"
#include "VitaConfig.h"
#include "mesh_work_stats.h"
#endif

namespace NerfStream {
struct PreparedVertex { std::uint16_t index; std::uint8_t u, v; };
static_assert(sizeof(PreparedVertex)==4);
// The engine thread owns the pool. Worker reads finish before Emit returns.
// Never retain model pointers, transforms or GPU buffers.
struct Topology {
    struct Entry {
        std::uint32_t id;
        std::size_t first, faces, offset, count, highest, unique;
        std::uint64_t generation;
    };
    static constexpr std::size_t capacity=24576;
    PreparedVertex data[capacity*3];
    // Each corner needs both its position index and its UV bytes.
    // Preserve texture seams. Only build the remap on a topology miss.
    std::uint16_t indices[capacity*3];
    std::uint16_t table[4096];
    Entry slots[256]{};
    std::size_t used=0;
    std::uint64_t serial=0;

    Entry& slot(std::uint32_t id,std::size_t first) {
        return slots[((id*2654435761u)^(std::uint32_t(first)*2246822519u))>>24];
    }
    const PreparedVertex* find(std::uint32_t id,std::size_t first,std::size_t faces,
                               std::size_t limit,std::size_t& count) {
        const auto& e=slot(id,first);
        if (!id || e.id!=id || e.first!=first || e.faces!=faces || e.highest>=limit)
            return nullptr;
        count=e.count;
        return data+e.offset*3;
    }
    void store(std::uint32_t id,std::size_t first,std::size_t faces,
               const PreparedVertex* src,std::size_t count,std::size_t highest,bool indexed) {
        if (!id || count>capacity) return;
        if (used+count>capacity) {
            for (auto& e:slots) e.id=0;
            used=0;
        }
        auto* dst=data+used*3;
        std::size_t unique=0;
        if(indexed && count>=16 && count<=1024) {
            std::fill_n(table,4096,std::uint16_t(0));
            for(std::size_t i=0;i<count*3;++i) {
                const auto v=src[i];
                const std::uint32_t key=v.index|(std::uint32_t(v.u)<<16)|(std::uint32_t(v.v)<<24);
                unsigned h=(key*2654435761u)>>20;
                while(table[h] && std::memcmp(dst+table[h]-1,&v,sizeof(v))!=0)
                    h=(h+1)&4095;
                if(!table[h]) {
                    dst[unique++]=v;
                    table[h]=std::uint16_t(unique);
                }
                indices[used*3+i]=table[h]-1;
            }
            if(unique*4>count*9)unique=0; // require at least 25% fewer vertices
        }
        if(!unique)std::memcpy(dst,src,count*3*sizeof(*src));
        slot(id,first)={id,first,faces,used,count,highest,unique,++serial};
        used+=count;
    }
};
inline Topology topology{};

// One candidate per hash slot. Admit only on the second consecutive
// observation, avoiding extra payload writes for one-off frame pairs.
// The insertion serial covers the model, UV seams and material run, even
// if the topology pool wraps. Shader interpolation stays per draw.
struct PoseSlot {
    static constexpr std::size_t limit=384;
    std::uint64_t generation=0;
    std::size_t a=0,b=0;
    float scale[4]{};
    bool ready=false;
    alignas(16) unsigned char bytes[limit*14*sizeof(float)];
    enum State { Cold, Build, Hit };
    State lookup(std::uint64_t key,std::size_t x,std::size_t y,const float (&uv)[4]) {
        if(generation==key && a==x && b==y && !std::memcmp(scale,uv,sizeof(scale)))
            return ready ? Hit : Build;
        generation=key;
        a=x;
        b=y;
        std::memcpy(scale,uv,sizeof(scale));
        ready=false;
        return Cold;
    }
};
inline PoseSlot poses[32]{};
static_assert(sizeof(poses)<680*1024);

// Each partition owns distinct output vertices. No engine callbacks, texture
// lookups, GL operations, allocation, or mutable UObject reads on workers.
template<class Vertex,class Mesh>
inline void Fill(Vertex* out, const PreparedVertex* input, const Mesh& mesh,
                 std::size_t first,std::size_t end,std::size_t off0,std::size_t off1,
                 float us,float vs,float um,float vm) {
    if (first>=end) return;
    const auto* positions=mesh.Verts.data()+off0;
    const auto* normals=mesh.Normals.data()+off0;
    if (off0==off1) {
        for (std::size_t i=first;i<end;++i) {
            const auto& q=input[i];
            const auto& p=positions[q.index];
            const auto& n=normals[q.index];
            out[i]=Vertex{{p.x,p.y,p.z},{p.x,p.y,p.z},{n.x,n.y,n.z},{n.x,n.y,n.z},
                          {(q.u*us)*um,(q.v*vs)*vm}};
        }
        return;
    }
    const auto* nextPositions=mesh.Verts.data()+off1;
    const auto* nextNormals=mesh.Normals.data()+off1;
    for (std::size_t i=first;i<end;++i) {
        const auto& q=input[i];
        const auto& p=positions[q.index];
        const auto& t=nextPositions[q.index];
        const auto& n=normals[q.index];
        const auto& m=nextNormals[q.index];
        out[i]=Vertex{{p.x,p.y,p.z},{t.x,t.y,t.z},{n.x,n.y,n.z},{m.x,m.y,m.z},
                      {(q.u*us)*um,(q.v*vs)*vm}};
    }
}
struct Range { std::size_t first,end; };
inline Range Partition(std::size_t total,unsigned part) {
    return {total*part/3,total*(part+1)/3};
}
// Only consecutive opaque faces using exactly the same material can share a
// reservation. Keep short runs on the normal path so they can still coalesce.
template<class Faces, class Matches, class Read, class Device, class Scene, class Info, class Mesh>
inline std::size_t Emit(const Faces& faces, std::size_t first, Matches matches, Read read,
                        Device* device, Scene* frame, Info& info, unsigned flags,
                        const Mesh& mesh, const int* offsets, float us, float vs, bool& available, std::uint32_t id=0) {
    if (!available || first>=faces.size() || offsets[0] < 0 || offsets[1] < 0 || faces.size() - first < 4) return 0;
    const std::size_t last = std::max(offsets[0], offsets[1]);
    const std::size_t limit = std::min(mesh.Verts.size(), mesh.Normals.size());
    if (last >= limit) return 0;
    const std::size_t maxCount = std::min<std::size_t>(faces.size() - first, 2000);
    // Fixed upper bound: 6000 vertices, less than 24 KiB on ARM, engine stack only.
    PreparedVertex scratch[6000];
    std::size_t count=0, highest=0;
    const auto* prepared=id ? topology.find(id,first,faces.size(),limit-last,count) : nullptr;
    const std::uint16_t* elements=nullptr;
    std::size_t unique=0;
    if (prepared) {
        const auto& entry=topology.slot(id,first);
        unique=entry.unique;
        if(unique)elements=topology.indices+entry.offset*3;
    }
    if (!prepared) {
      bool complete=true;
      for (; count < maxCount; ++count) {
        const auto& face = faces[first + count];
        if (!matches(face)) break;
        int k = 0;
        for (; k < 3; ++k) {
            std::uint8_t u=0, v=0;
            const std::size_t index=read(face,k,u,v);
            // Wider remaps stay on the validated single-face path.
            if(index>=limit-last || index>UINT16_MAX) break;
            highest=std::max(highest,index);
            scratch[count*3+k]={std::uint16_t(index),u,v};
        }
        if (k != 3) { complete=false; break; }
      }
      if (count<4) return 0;
#ifdef __vita__
      static const bool indexed=VitaConfigInt("gpu_indexed",1)!=0;
#else
      constexpr bool indexed=true;
#endif
      prepared=scratch;
      if (id && complete) {
          topology.store(id,first,faces.size(),scratch,count,highest,indexed);
          // Use a newly validated indexed run on its very first draw.
          const auto* fresh=topology.find(id,first,faces.size(),limit-last,count);
          if(fresh) {
              prepared=fresh;
              const auto& entry=topology.slot(id,first);
              unique=entry.unique;
              if(unique)elements=topology.indices+entry.offset*3;
          }
      }
    }
#ifdef __vita__
    else {
        ++NerfMeshWork::stats.topologyHits;
        NerfMeshWork::stats.topologyTris+=count;
    }
#endif
#ifdef __vita__
    static const bool usePoses=VitaConfigInt("mesh_pose_cache",1)!=0;
#else
    constexpr bool usePoses=true;
#endif
    float um = 0, vm = 0;
    auto* out = device->NerfGpuReserve(frame, info, flags, unsigned(count), um, vm, elements, unsigned(unique));
    if (!out) {
        // Serial GL or shader fallback. Do not rescan the tail for every face.
        available = false;
        return 0;
    }
    // The queue owns this exact range through submission. No callbacks or
    // heap operations between reserving it and filling the last vertex.
    using Vertex = std::remove_reference_t<decltype(*out)>;
    static_assert(sizeof(Vertex) == 14 * sizeof(float));
    const std::size_t total=unique ? unique : count*3;
    const std::size_t off0=offsets[0],off1=offsets[1];
#ifdef __vita__
    if(unique) {
        ++NerfMeshWork::stats.indexedDraws;
        NerfMeshWork::stats.verticesSaved+=count*3-unique;
    }
#endif
    static_assert(std::is_trivially_copyable_v<Vertex>);
    PoseSlot* build=nullptr;
    if(usePoses && unique && unique<=PoseSlot::limit) {
        const auto key=topology.slot(id,first).generation;
        auto& slot=poses[key%32];
        const float uv[]={us,vs,um,vm};
        const auto state=slot.lookup(key,off0,off1,uv);
        if(state==PoseSlot::Hit) {
            std::memcpy(out,slot.bytes,total*sizeof(Vertex));
#ifdef __vita__
            ++NerfMeshWork::stats.poseHits;
            NerfMeshWork::stats.poseVertices+=total;
#endif
            device->NerfGpuEnd();
            return count;
        }
#ifdef __vita__
        ++NerfMeshWork::stats.poseMisses;
#endif
        if(state==PoseSlot::Build)build=&slot;
    }
#ifdef __vita__
    auto fill=[&](int part) {
        const auto range=Partition(total,unsigned(part));
        Fill(out,prepared,mesh,range.first,range.end,off0,off1,us,vs,um,vm);
    };
    static const bool parallel=VitaConfigInt("mesh_stream_workers",1)!=0;
    static const unsigned threshold=unsigned(std::clamp(VitaConfigInt("mesh_stream_worker_min",384),128,6000));
    // Alloc reserves ordinary malloc-backed recording-arena memory. Submit
    // happens later on the engine thread. Join is mandatory before End.
    // Threshold is output vertices, not expanded triangle count.
    const bool large=total>=threshold;
    const auto began=large?sceKernelGetProcessTimeWide():0;
    if(parallel && large && VitaJobs::Mode()>=2 &&
       !VitaJobs::asyncActive && !VitaJobs::AnyLane()) {
        const unsigned workersBefore=VitaJobs::executed[1].load()+VitaJobs::executed[2].load();
        struct Job { decltype(fill)* fn; } job{&fill};
        VitaJobs::Run([](void* ctx,int part){(*static_cast<Job*>(ctx)->fn)(part);},&job,3);
        ++NerfMeshWork::stats.parallelBatches;
        NerfMeshWork::stats.parallelTris+=count;
        NerfMeshWork::stats.parallelUs+=sceKernelGetProcessTimeWide()-began;
        NerfMeshWork::stats.workerJobs+=VitaJobs::executed[1].load()+VitaJobs::executed[2].load()-workersBefore;
    } else
#endif
    {
        Fill(out,prepared,mesh,0,total,off0,off1,us,vs,um,vm);
#ifdef __vita__
        if(large) {
            ++NerfMeshWork::stats.serialBatches;
            NerfMeshWork::stats.serialTris+=count;
            NerfMeshWork::stats.serialUs+=sceKernelGetProcessTimeWide()-began;
        }
#endif
    }
    if(build) {
        std::memcpy(build->bytes,out,total*sizeof(Vertex));
        build->ready=true;
    }
    device->NerfGpuEnd();
    return count;
}

template<class Mesh, class Face>
inline std::size_t LodIndex(const Mesh& mesh, int base, const Face& face, int k, std::uint8_t& u, std::uint8_t& v) {
    const std::size_t wi = face.Indices[k];
    if (wi >= mesh.Wedges.size() || base < 0) return std::size_t(-1);
    const auto& wedge = mesh.Wedges[wi];
    const std::size_t i = std::size_t(wedge.Vertex) + base;
    u = wedge.U;
    v = wedge.V;
    if (mesh.ReMapAnimVerts.empty()) return i;
    return i < mesh.ReMapAnimVerts.size() ? std::size_t(mesh.ReMapAnimVerts[i]) : std::size_t(-1);
}
}
