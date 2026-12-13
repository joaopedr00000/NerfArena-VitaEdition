#include <algorithm>
#include <cassert>
#include <cstddef>
#include <cstdio>
#include <random>
#include "VitaClipBits.h"

int main() {
    std::mt19937 rng(4201);
    unsigned queries=0;
    for(int w : {1,31,32,33,63,64,127,511,512,992,993,1024}) {
        VitaClipBits b;
        b.Resize(w,41);
        for(int epoch=0;epoch<8;++epoch) {
            b.Clear();
            for(int j=0;j<1200;++j) {
                int y=int(rng()%41);
                int x0=int(rng()%(w+20))-10, x1=int(rng()%(w+20))-10;
                if(x0>x1) std::swap(x0,x1);
                if(j%3==0) b.Fill(y,x0,x1);
                int top=int(rng()%41), bottom=int(rng()%42);
                if(top>bottom) std::swap(top,bottom);
                bool reference=false;
                for(int row=top;row<bottom;++row) reference |= b.IsVisible(row,x0,x1);
                b.fastRows=false;
                assert(b.AnyOpen(top,bottom,x0,x1)==reference);
                b.fastRows=true;
                assert(b.AnyOpen(top,bottom,x0,x1)==reference);
                ++queries;
            }
            for(int row=0;row<41;++row) b.Fill(row,0,w);
            assert(!b.AnyOpen(0,41,0,w));
            b.Clear();
            assert(b.AnyOpen(0,41,0,w));
        }
    }
    std::printf("%u exact rectangle queries passed\n",queries);
}
