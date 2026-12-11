#include "log_cleanup.h"
#include <cassert>
#include <iostream>
int main() {
    for(auto name:{"nerf.log","nerf-prev.log","nerf-B01.log","nerf-B10.log","nerf-B17.log","vita-main-B17-prev.log","input-B16-2.log","frame-trace-B11-prev-3.log","menu-B09.log","gpu-B17-stage.log"})
        assert(NerfOldLog(name,18));
    for(auto name:{"nerf-B18.log","nerf-B18-prev.log","nerf-B19.log","nerf-B18-1.log","gpu-B18-stage.log","gpu-B17-trial.pending","render-B17.cfg","nerf-B17.psp2dmp","psp2core-1.psp2dmp","save.log","game/nerf-B17.log","nerf-B17-foo.log","nerf-B0.log","nerf-B9999999.log","nerf-B17.log.bak","nerf-B17-prev.cfg","nerf-B17-","gpu-B17.log","unrelated.log"})
        assert(!NerfOldLog(name,18));
    for(unsigned v=2;v<=999;++v) {
        assert(NerfOldLog("menu-B"+std::to_string(v-1)+".log",v));
        assert(!NerfOldLog("menu-B"+std::to_string(v)+".log",v));
        assert(!NerfOldLog("menu-B"+std::to_string(v+1)+".log",v));
    }
    std::cout<<"Log-name checks passed\n";
}
