#include "arena56.h"
#include <cassert>
#include <cstring>
#include <cstdio>
int main(){
    NerfArena56::Large a,b;
    constexpr size_t n=384*1024;
    auto* p=a.Alloc(n);auto* q=a.Alloc(n);
    assert(p!=q&&a.Retained()==2*n);
    std::memset(p,31,n);std::memset(q,51,n);
    auto* other=b.Alloc(n);assert(other!=p&&other!=q);
    for(int i=0;i<10;++i){
        a.Reset();auto* x=a.Alloc(n);auto* y=a.Alloc(n);
        assert(x==p&&y==q&&x!=y);
        assert(static_cast<unsigned char*>(x)[0]==31&&static_cast<unsigned char*>(y)[0]==51);
    }
    auto* t=a.Alloc(3*1024*1024);assert(t!=p&&t!=q);
    assert(a.Retained()<=NerfArena56::Large::Limit);
    a.Reset();assert(a.hits==20);
    puts("Bounded GL recording-slot arena reuse and isolation passed");
}
