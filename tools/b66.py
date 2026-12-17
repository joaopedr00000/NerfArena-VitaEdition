"""B67 audit: preserve B65 gameplay and distinguish valid CPU samples."""
from pathlib import Path
import sys
from cortex_a9 import once, edit

def main(root):
    v=root/"vita"
    p=v/"VitaRenderDevice.cpp"
    s=p.read_text()
    a=s.index("            static uint64_t lastCpu[4]{};")
    b=s.index("            LogMessage(cpu);",a)+len("            LogMessage(cpu);")
    s=s[:a]+r'''            static uint64_t lastCpu[4]{}, lastWall=0;
            static SceUID lastId[4]={-1,-1,-1,-1};
            static bool valid[4]{};
            const uint64_t wall=sceKernelGetSystemTimeWide();
            const uint64_t elapsed=lastWall && wall>lastWall ? wall-lastWall : 0;
            SceUID ids[4]={sceKernelGetThreadId(),VitaJobs::nerfThreadIds[0],
                VitaJobs::nerfThreadIds[1],gl->Threaded()?gl->NerfThreadId():-1};
            std::string cpu="B67 CPU: elapsed_us="+std::to_string(elapsed);
            for(int i=0;i<4;++i) {
                const std::string prefix=" t"+std::to_string(i);
                SceKernelThreadInfo info{};
                info.size=sizeof(info);
                const int rc=ids[i]>=0?sceKernelGetThreadInfo(ids[i],&info):-1;
                cpu+=prefix+"_id="+std::to_string(ids[i])+prefix+"_rc="+std::to_string(rc);
                if(rc<0){valid[i]=false;cpu+=prefix+"_valid=0";continue;}
                uint64_t clocks=0;
                static_assert(sizeof(info.runClocks)==sizeof(clocks),"runClocks size");
                std::memcpy(&clocks,&info.runClocks,sizeof(clocks));
                const bool deltaValid=valid[i] && lastId[i]==ids[i] && elapsed && clocks>=lastCpu[i];
                cpu+=prefix+"_valid="+std::to_string(deltaValid?1:0);
                cpu+=prefix+"_run_raw="+std::to_string(clocks);
                if(deltaValid)cpu+=prefix+"_run_delta="+std::to_string(clocks-lastCpu[i]);
                cpu+=prefix+"_last_core="+std::to_string(info.lastExecutedCpuId);
                lastCpu[i]=clocks;lastId[i]=ids[i];valid[i]=true;
            }
            lastWall=wall;
            LogMessage(cpu);'''+s[b:]
    p.write_text(s)
    for name in ("vita_main.cpp","VitaConfig.h","VitaRenderDevice.cpp","NerfSessionLog.h"):
        p=v/name
        p.write_text(p.read_text().replace("B65-NetLab2","B67-LanTransport").replace("B65","B67"))
    edit(v/"CMakeLists.txt",'"00.65"','"00.67"')
    edit(v/"vita_main.cpp","NerfOldLog(item.d_name,65)","NerfOldLog(item.d_name,67)")
    p=v/"CMakeLists.txt"
    marker="include("+chr(36)+"{CMAKE_CURRENT_LIST_DIR}/flipendo-vita.cmake)"
    cmake=r'''set(NERF_PGO_MODE "OFF" CACHE STRING "OFF, GENERATE, USE")
set(NERF_PGO_DIR "" CACHE STRING "GCC profile directory")
if(NOT NERF_PGO_MODE STREQUAL "OFF")
    if(NOT NERF_PGO_DIR)
        message(FATAL_ERROR "Set NERF_PGO_DIR explicitly")
    endif()
    if(NERF_PGO_MODE STREQUAL "GENERATE")
        add_compile_options("-fprofile-generate=${NERF_PGO_DIR}" -fprofile-update=atomic)
        add_link_options("-fprofile-generate=${NERF_PGO_DIR}")
        add_compile_definitions(NERF_PGO_GENERATE=1)
    elseif(NERF_PGO_MODE STREQUAL "USE")
        add_compile_options("-fprofile-use=${NERF_PGO_DIR}" -Werror=missing-profile -Werror=coverage-mismatch)
        add_link_options("-fprofile-use=${NERF_PGO_DIR}")
    else()
        message(FATAL_ERROR "Invalid NERF_PGO_MODE")
    endif()
    add_compile_options("-fprofile-prefix-path=${CMAKE_BINARY_DIR}")
    add_link_options("-fprofile-prefix-path=${CMAKE_BINARY_DIR}")
endif()
'''
    p.write_text(once(p.read_text(),marker,cmake+marker))
    p=v/"vita_main.cpp"
    s='#ifdef NERF_PGO_GENERATE\nextern "C" void __gcov_dump(void);\n#endif\n'+p.read_text()
    s=once(s,"sceKernelExitProcess(status);",'''#ifdef NERF_PGO_GENERATE
    if(status==0) __gcov_dump();
#endif
    sceKernelExitProcess(status);''')
    p.write_text(s)
    print("B67: valid runtime deltas, optional PGO configuration, unchanged gameplay.")

if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
