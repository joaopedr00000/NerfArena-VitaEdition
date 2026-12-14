#pragma once
#include <cstddef>
#include <cstdlib>
#include <new>
#include <array>
#include <vector>
namespace NerfArena56 {
// Recording-slot-owned storage; Reset only after the GL consumer finishes.
// A small bounded pool is reused, never reallocating an in-flight block.
class Large {
    struct Block { void* ptr=nullptr; std::size_t size=0; bool used=false; };
    std::array<Block,4> cache{};
    std::vector<void*> transient;
    std::size_t retained=0;
public:
    static constexpr std::size_t Limit=2*1024*1024;
    unsigned hits=0,misses=0;
    Large()=default;
    Large(const Large&)=delete;
    Large& operator=(const Large&)=delete;
    ~Large(){for(auto& b:cache)std::free(b.ptr);for(auto p:transient)std::free(p);}
    void* Alloc(std::size_t size) {
        Block* best=nullptr;
        for(auto& b:cache)if(!b.used && b.ptr && b.size>=size && (!best || b.size<best->size))best=&b;
        if(best){best->used=true;++hits;return best->ptr;}
        ++misses;
        for(auto& b:cache)if(!b.ptr && size<=Limit-retained) {
            void* p=std::malloc(size);if(!p)throw std::bad_alloc();
            b={p,size,true};retained+=size;return p;
        }
        void* p=std::malloc(size);if(!p)throw std::bad_alloc();
        try{transient.push_back(p);}catch(...){std::free(p);throw;}
        return p;
    }
    void Reset(){for(auto& b:cache)b.used=false;for(auto p:transient)std::free(p);transient.clear();}
    std::size_t Retained()const{return retained;}
};
}
