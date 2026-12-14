#include "mesh_stream.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <vector>
#include <thread>
struct Face { unsigned Indices[3]{2,0,1}; int material=7; };
struct Vertex { float a[3], b[3], c[3], d[3], uv[2]; };
struct Point { float x,y,z; };
struct Wedge { unsigned Vertex, U, V; };
struct Mesh {
    std::vector<Point> Verts, Normals;
    std::vector<unsigned> ReMapAnimVerts{0,2,1};
    std::vector<Wedge> Wedges{{0,5,2},{1,123,252},{2,19,14}};
};
struct Device {
    std::vector<Vertex> out;
    std::vector<uint16_t> indices;
    bool fail=false;
    int draws=0;
    Vertex* NerfGpuReserve(int*, int&, unsigned flags, unsigned n, float& u, float& v,const uint16_t* elements,unsigned unique) {
        assert(flags==77 && n<=2000 && n>=4);
        if (fail) return nullptr;
        u=.003f; v=.034f;
        indices.clear();
        if(elements)indices.assign(elements,elements+n*3);
        out.resize(unique?unique:3*n);
        return out.data();
    }
    void NerfGpuEnd(){++draws;}
};
int main(){
    Mesh m;
    Device d;
    for(int i=0;i<6;++i){
        m.Verts.push_back({i+.25f,i-.2f,i*1.5f});
        m.Normals.push_back({i-.93f,i+.77f,i*1.3f});
    }
    NerfStream::PreparedVertex same{2,20,50};
    Vertex result{};
    NerfStream::Fill(&result,&same,m,0,1,3,3,1,2,.5f,.25f);
    auto pos=m.Verts[5], normal=m.Normals[5];
    Vertex expected{{pos.x,pos.y,pos.z},{pos.x,pos.y,pos.z},
                    {normal.x,normal.y,normal.z},{normal.x,normal.y,normal.z},{10,25}};
    assert(!std::memcmp(&result,&expected,sizeof(result)));
    std::vector<Face> f(2010);
    int info=0;
    bool available=true;
    int offsets[]={0,3};
    unsigned reads=0;
    auto emit=[&](std::size_t first,unsigned id=0) {
        return NerfStream::Emit(f,first,[](const Face& x){return x.material==7;},
            [&](const Face& x,int k,uint8_t& u,uint8_t& v){++reads;return NerfStream::LodIndex(m,0,x,k,u,v);},
            &d,&info,info,77,m,offsets,.534f,1.012f,available,id);
    };
    assert(emit(0)==2000 && d.out.size()==6000);
    assert(reads==6000);
    assert(emit(2000)==10 && d.draws==2);
    f[16].material=3;
    f[8].Indices[0]=99;
    assert(emit(0)==8 && emit(8)==0 && emit(9)==7);
    for(std::size_t k=0;k<d.out.size();++k) {
        auto w=m.Wedges[f[9+k/3].Indices[k%3]];
        unsigned i=m.ReMapAnimVerts[w.Vertex];
        auto a=m.Verts[i],b=m.Verts[i+3],c=m.Normals[i],n=m.Normals[i+3];
        float old[]={a.x,a.y,a.z,b.x,b.y,b.z,c.x,c.y,c.z,n.x,n.y,n.z,w.U*.534f,w.V*1.012f};
        old[12]*=.003f; old[13]*=.034f;
        assert(!std::memcmp(old,&d.out[k],sizeof(old)));
    }
    d.fail=true;
    assert(emit(0)==0);
    d.fail=false;
    assert(!available && emit(0)==0);
    available=true;
    assert(emit(2010-3)==0);
    offsets[1]=4;
    assert(emit(0)==0);
    offsets[1]=3;
    m.ReMapAnimVerts.resize(1);
    assert(emit(0)==0);
    m.ReMapAnimVerts.clear();
    assert(emit(0)==8 && d.draws==5);
    // Preserve remap precision on the direct path and reject wide indices
    // from the packed stream before acquiring a writable queue range.
    m.ReMapAnimVerts={0,1,65536};
    m.Verts.resize(65540);
    m.Normals.resize(65540);
    assert(emit(0)==0 && d.draws==5);
    uint8_t u=0,v=0;
    assert(NerfStream::LodIndex(m,0,f[0],0,u,v)==65536);
    m.ReMapAnimVerts[2]=65535;
    m.Wedges[2].U=255;
    assert(emit(0)==8 && d.out.front().uv[0]==(255.f*.534f)*.003f);
    // Same topology, different poses. Check the index bound even on hits.
    m.ReMapAnimVerts={0,2,1};
    m.Verts.resize(6);
    m.Normals.resize(6);
    assert(emit(0,2)==8);
    unsigned partialReads=reads;
    assert(emit(0,2)==8 && reads>partialReads); // malformed run never cached
    f[8].material=3;
    assert(emit(0,3)==8);
    auto baseline=d.out;
    unsigned before=reads;
    assert(emit(0,3)==8 && reads==before);
    assert(!std::memcmp(baseline.data(),d.out.data(),d.out.size()*sizeof(Vertex)));
    offsets[1]=4;
    assert(emit(0,3)==0 && reads>before);
    offsets[1]=0;
    m.Verts[1].x=900;
    assert(emit(0,3)==8);
    auto changed=d.out;
    assert(emit(0)==8 && !std::memcmp(changed.data(),d.out.data(),d.out.size()*sizeof(Vertex)));
    m.Wedges[2].U=17;
    assert(emit(0,5)==8 && d.out.front().uv[0]==(17.f*.534f)*.003f);
    assert(emit(f.size()+1,5)==0);
    // Exercise eviction and both the cache and serial paths.
    f[8].Indices[0]=2;
    f[8].material=7;
    f[16].material=7;
    for(unsigned key=10;key<=40;++key) {
        assert(emit(0,key)==2000);
        before=reads;
        assert(emit(0,key)==2000 && reads==before);
    }
    assert(emit(0,10)==2000 && reads>before);
    f[100].material=3;
    for(int j=0;j<100;++j)f[j].material=7;
    assert(emit(0,102)==100 && d.indices.empty());
    auto full=d.out;
    assert(emit(0,102)==100 && d.indices.size()==300 && d.out.size()==3);
    for(size_t j=0;j<full.size();++j)
        assert(!std::memcmp(&full[j],&d.out.at(d.indices[j]),sizeof(Vertex)));
    // Same position and normal but a UV seam must remain two vertices.
    m.Wedges.push_back({2,33,41});
    f[1].Indices[0]=3;
    offsets[1]=3;
    assert(emit(0,103)==100 && d.indices.empty());
    full=d.out;
    assert(emit(0,103)==100 && d.out.size()==4 && d.indices[0]!=d.indices[3]);
    for(size_t j=0;j<full.size();++j)
        assert(!std::memcmp(&full[j],&d.out.at(d.indices[j]),sizeof(Vertex)));
    auto reference=d.out;
    auto key=NerfStream::topology.slot(103,0).generation;
    auto& slot=NerfStream::poses[key%32];
    assert(!slot.ready && emit(0,103)==100 && slot.ready);
    d.out.clear();
    assert(emit(0,103)==100 && !std::memcmp(d.out.data(),reference.data(),4*sizeof(Vertex)));
    offsets[1]=0;
    assert(emit(0,103)==100 && !slot.ready);
    assert(std::memcmp(d.out.data(),reference.data(),4*sizeof(Vertex)));
    assert(emit(0,103)==100 && slot.ready);
    float uv[]={.534f,1.012f,.003f,.034f};
    assert(slot.lookup(key,0,0,uv)==slot.Hit);
    uv[2]=.5f;
    assert(slot.lookup(key,0,0,uv)==slot.Cold);
    assert(slot.lookup(key,0,0,uv)==slot.Build);
    assert(slot.lookup(key+32,0,0,uv)==slot.Cold);
    f[1].Indices[0]=2;
    offsets[1]=0;
    f[100].material=7;
    d.fail=true;
    assert(emit(0,10)==0 && !available);
    // Three independent partitions reproduce serial payload exactly.
    for(std::size_t count: {1u,2u,3u,127u,384u,767u,768u,769u,2000u}) {
        std::vector<NerfStream::PreparedVertex> input(count*3);
        for(std::size_t i=0;i<input.size();++i) input[i]={uint16_t(i%3),uint8_t(i%256),uint8_t(i%113)};
        std::vector<Vertex> serial(input.size()), split(input.size());
        NerfStream::Fill(serial.data(),input.data(),m,0,input.size(),0,3,.534f,1.012f,.003f,.034f);
        auto work=[&](unsigned part) {
            auto range=NerfStream::Partition(input.size(),part);
            NerfStream::Fill(split.data(),input.data(),m,range.first,range.end,0,3,.534f,1.012f,.003f,.034f);
        };
        std::thread a(work,0),b(work,1);
        work(2);a.join();b.join();
        assert(!std::memcmp(serial.data(),split.data(),serial.size()*sizeof(Vertex)));
    }
    std::puts("Mesh stream single index pass, byte-equivalent partitions, run limits and fallback paths passed");
}
