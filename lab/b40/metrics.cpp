#include <algorithm>
#include <stdexcept>
#include <cstdio>
#include <cstdint>
#include <string>
static int VitaConfigInt(const char*,int fallback) { return fallback; }
static std::uint64_t sceKernelGetSystemTimeWide() { return 100; }
namespace NerfSessionLog {
inline void Write(const char* key,const std::string& text){printf("[%s] %s\n", key, text.c_str());}
}
#include "HostMetrics.h"
int main(){
 using namespace NerfFrameMetrics;
 puts("LoadMap PM-Amateur.nrf: start:");
 for(int i=0;i<4;i++) printf("WarBots.B%d: PM-Amateur.B%d auto startup begin\n", i,i);
 std::uint64_t now=100;
 Begin(0,0,now,0);
 for(int i=0;i<2040;i++){
   tick=4000;draw=11000;audio=300;preRender=500;renderOverlays=1200;postRender=1300;
   bsp+=500;visibility+=1200;lightJoin+=80;opaque+=2300;actors+=1700;translucent+=700;portals+=1000;
   streamTris+=1827;reusedLists+=48;atlasSaved+=2;hudWholeSkipped+=(i==783);
   canvasActor+=800;cpuGroups+=8;cpuTris+=62;nameHits+=12;texelsSkipped+=2048;
   frameRebuildMs=1.25;
   now+=(i==119 || i==120 ? 100000 : 17000);
   Begin(0,0,now,i%4?500:0);
 }
}
