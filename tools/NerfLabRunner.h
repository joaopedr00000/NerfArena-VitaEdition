#pragma once
#include "NerfLab08Plan.h"
#include "NerfFrameMetrics.h"
#include "NerfSessionLog.h"
#include <array>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
namespace NerfLab {
struct Motion {double distance=0,pct=0;unsigned frames=0;uint64_t us=0;unsigned fire=0,recovery=0;};
inline Motion (*MotionData)()=nullptr;
struct Stats {
    uint64_t n=0,us=0,max=0,tick=0,draw=0,nav=0,hud=0,gl=0,over33=0,over50=0,over100=0;
    std::array<unsigned,2049> bins{};
    void Add(uint64_t t){
        ++n;us+=t;max=std::max(max,t);over33+=t>33333;over50+=t>50000;over100+=t>100000;
        ++bins[std::min<uint64_t>(2048,t/500)];
        tick+=NerfFrameMetrics::tick;draw+=NerfFrameMetrics::draw;nav+=NerfFrameMetrics::nav;
        hud+=NerfFrameMetrics::preRender+NerfFrameMetrics::renderOverlays+NerfFrameMetrics::postRender;
        gl+=NerfFrameMetrics::glWait;
    }
    double P(unsigned p)const{
        uint64_t seen=0,target=(n*p+99)/100;
        for(size_t i=0;i<bins.size();++i){seen+=bins[i];if(seen>=target)return i*.5;}
        return 1024.;
    }
};
inline Stats stats;
inline int phase=0;
inline bool started=false,done=false,measuring=false;
inline uint64_t phaseBegin=0,last=0;
inline unsigned botSamples=0,botMin=999,botMax=0;
inline constexpr const char* Csv=VITA_DATA_ROOT "/lab08-results.csv";
inline void ObserveBots(unsigned n){if(measuring){++botSamples;botMin=std::min(botMin,n);botMax=std::max(botMax,n);}}
inline bool Report(){
    if(!stats.n || !stats.us)return false;
    const Motion m=MotionData?MotionData():Motion{};
    const bool eligible=botSamples && botMin==4 && botMax==4 && m.frames && m.pct>=30 && m.distance>=500;
    const double n=double(stats.n);
    char row[1024];
    using U=unsigned long long;
    std::snprintf(row,sizeof(row),"%d,%s,%llu,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.3f,%.3f,%llu,%llu,%.3f,%.3f,%.3f,%.3f,%.3f,%u,%u,%u,%.3f,%.3f,%.3f,%u,%u,%d",
        phase+1,NerfLab08::Names[phase],U(stats.n),stats.us/1000000.,n*1000000./stats.us,stats.us/n/1000.,
        stats.P(50),stats.P(95),stats.P(99),stats.max/1000.,100.*stats.over33/n,U(stats.over50),U(stats.over100),
        stats.tick/n/1000.,stats.draw/n/1000.,stats.nav/n/1000.,stats.hud/n/1000.,stats.gl/n/1000.,
        botSamples,botSamples?botMin:0,botMax,m.distance,m.pct,m.us/n/1000.,m.fire,m.recovery,int(eligible));
    NerfSessionLog::Write("LAB_RESULT",std::string(row),true);
    FILE* f=std::fopen(Csv,"a");
    if(!f){NerfSessionLog::Write("LAB","STOP CSV open failed",true);return false;}
    const int written=std::fprintf(f,"%s\n",row);const int closed=std::fclose(f);
    return written>0 && closed==0;
}
inline bool Expired(){return NerfLab08::boot && NerfFrameMetrics::Now()-NerfLab08::boot>=uint64_t(NerfLab08::Cap)*1000000;}
template<class Reload> bool Start(Reload reload){
    if(phase>=NerfLab08::Count){done=true;NerfSessionLog::Write("LAB","COMPLETE",true);return false;}
    if(Expired()){done=true;NerfSessionLog::Write("LAB","STOP time limit",true);return false;}
    NerfLab08::profile.store(phase,std::memory_order_relaxed);
    stats=Stats{};measuring=false;last=0;botSamples=0;botMin=999;botMax=0;
    NerfSessionLog::Write("LAB","START phase="+std::to_string(phase+1)+" profile="+NerfLab08::Names[phase]+" warmup_s=20 measure_s=90",true);
    std::srand(12345u);reload();phaseBegin=NerfFrameMetrics::Now();
    return true;
}
template<class Reload> bool Step(bool correctMap,Reload reload){
    if(done)return false;
    if(Expired()){done=true;NerfSessionLog::Write("LAB","STOP absolute 19 minute limit; partial phase omitted",true);return false;}
    if(!started){
        started=true;
        std::remove(VITA_DATA_ROOT "/lab08-results-prev.csv");std::rename(Csv,VITA_DATA_ROOT "/lab08-results-prev.csv");
        FILE* f=std::fopen(Csv,"w");
        if(!f){done=true;return false;}
        std::fputs("phase,profile,frames,seconds,fps,mean_ms,p50_ms,p95_ms,p99_ms,max_ms,over33_pct,over50,over100,tick_ms,draw_ms,nav_ms,hud_ms,gl_wait_ms,bot_samples,bot_min,bot_max,motion_distance,moving_pct,pilot_ms,fire_commands,recoveries,eligible\n",f);
        if(std::fclose(f)!=0){done=true;return false;}
        return Start(reload);
    }
    if(!correctMap){done=true;NerfSessionLog::Write("LAB","STOP unexpected map change; no retry",true);return false;}
    const uint64_t now=NerfFrameMetrics::Now();
    if(now-phaseBegin<uint64_t(NerfLab08::Warm)*1000000)return true;
    if(!measuring){measuring=true;last=now;NerfSessionLog::Write("LAB","MEASURE phase="+std::to_string(phase+1),true);return true;}
    if(now>last)stats.Add(now-last);
    last=now;
    if(stats.us>=uint64_t(NerfLab08::Measure)*1000000){
        if(!Report()){done=true;return false;}
        ++phase;return Start(reload);
    }
    return true;
}
}
