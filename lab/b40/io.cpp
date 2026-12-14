#include <cstdlib>
#include <cstring>
#include <vector>
#include <mutex>
#include <memory>
#include <cassert>
#include <stdexcept>
#include <cstdint>
#include <cstdio>
#include <unistd.h>
#include <malloc.h>
#include <string>
#include <algorithm>
enum class SeekPoint {begin,current,end};
struct File {
    virtual ~File() = default;
    virtual int64_t size() = 0;
    virtual void read(void*,size_t) = 0;
    virtual void write(const void*,size_t) = 0;
    virtual void seek(int64_t,SeekPoint) = 0;
    virtual uint64_t tell() = 0;
};
struct Exception {static void Throw(const char* s){ throw std::runtime_error(s); }};
namespace NerfHudWarm {bool active=true;}
namespace NerfFrameMetrics {unsigned hudWholeSkipped=0,gameplayDepth=0,gameplaySkipped=0;}
namespace NerfSessionLog {void Write(const std::string&, const std::string&, bool=false) {}}
namespace NerfAssetPrefetch {void Trim(){} bool Take(const std::string&,std::vector<uint8_t>&) {return false;}}
namespace NerfCacheBudget {
size_t Reserve() {return 64u<<20;}
size_t PackageLimit(){return 56u<<20;}
size_t Headroom(){return 144u<<20;}
size_t RetainLimit(){return 24u<<20;}
size_t Allowance(){return 80u<<20;}
}
int _newlib_heap_size_user=256*1024*1024;
static int enabled=1;
int VitaConfigInt(const char* key,int fallback){
 if(!strcmp(key,"hud_block_reads") || !strcmp(key,"gameplay_block_reads")) return enabled;
 if(!strcmp(key,"mem_travel_flush")) return 1;
 return fallback;
}
uint64_t sceKernelGetProcessTimeWide(){return 0;}
#include "HostIO.h"
int main(int argc, char** argv) {
 assert(argc==2);
 enabled=std::atoi(argv[1]);
 std::vector<uint8_t> mock(3333973);
 for(unsigned i=0;i<mock.size();++i) mock[i]=uint8_t(i*(i+55u)+i/7);
 auto* f=tmpfile(); assert(f && fwrite(mock.data(),1,mock.size(),f)==mock.size());
 fflush(f);
 FileImpl file(f,true);
 for(int n=0;n<3;n++){
    NerfHudWarm::active=(n==0);
    NerfFrameMetrics::gameplayDepth=(n==1);
    unsigned char target[91];
    for(int k=0;k<32;++k) {
        const unsigned offset=k*81059+1019;
        file.seek(offset);
        uint64_t before=FileImpl::statBytes;
        file.read(target,sizeof(target));
        assert(!memcmp(target,mock.data()+offset,sizeof(target)));
        if(k==23) {
            auto bytes=FileImpl::statBytes-before;
            printf("bounded=%d hud=%d read24=%zu\n",enabled,int(NerfHudWarm::active),size_t(bytes));
            assert(bytes==(enabled && n<2?16384:mock.size()));
        }
    }
    assert(FileImpl::slurpedNow==(enabled && n<2?0:mock.size()));
    VitaFileReleaseCaches();
    assert(!FileImpl::slurpedNow);
 }
 assert(NerfFrameMetrics::hudWholeSkipped==unsigned(enabled));
 assert(NerfFrameMetrics::gameplaySkipped==unsigned(enabled));
}
