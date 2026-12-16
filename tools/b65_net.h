#pragma once
#include "pc61_net.h"
#include "b65_wire.h"
#include <atomic>
#include <fstream>
#include <thread>

namespace NerfNet65 {
class Probe {
    std::thread worker;
    std::atomic<bool> running{false},cancel{false};
    static void log(const std::string& s){NerfSessionLog::Write("NET65",s,true);}
    struct Socket {int fd=-1;~Socket(){if(fd>=0)sceNetSocketClose(fd);}};
    void run(std::string host,int port) {
        using namespace NerfPC61;
        using namespace NerfWire65;
        if(port<1||port>65535){log("invalid game port");return;}
        uint32_t ip=0;
        if(!resolve(host,ip)){log("game DNS failed");return;}
        if(!labAddress(sceNetNtohl(ip))){
            log("public server join not enabled: v300 protocol validation required");return;
        }
        if(cancel.load())return;
        std::array<uint8_t,MaxPacket+1> packet{};
        std::ifstream file("ux0:data/nerfvita/nerf-hello.bin",std::ios::binary);
        if(!file){log("missing nerf-hello.bin: capture the original v300 PC client first datagram");return;}
        file.read(reinterpret_cast<char*>(packet.data()),packet.size());
        const auto count=file.gcount();
        if(file.bad()||count<1||count>static_cast<std::streamsize>(MaxPacket)){
            log("invalid captured datagram length");return;
        }
        Socket s{open(SCE_NET_SOCK_DGRAM)};
        if(s.fd<0){log("game UDP socket failed");return;}
        if(bind(s.fd,0,false)<0){log("game UDP bind failed");return;}
        auto remote=address(ip,sceNetHtons(uint16_t(port)));
        if(cancel.load())return;
        const int sent=sceNetSendto(s.fd,packet.data(),unsigned(count),0,sa(remote),sizeof(remote));
        if(sent!=count){log("game UDP send failed="+std::to_string(sent));return;}
        log("captured initial datagram sent bytes="+std::to_string(sent));
        const uint64_t end=now()+5000000;
        unsigned replies=0;
        while(!cancel.load()&&now()<end&&replies<8){
            SceNetSockaddrIn from{};unsigned len=sizeof(from);
            int got=sceNetRecvfrom(s.fd,packet.data(),packet.size(),0,sa(from),&len);
            if(got<0){
                if(!pending(got)){log("game UDP recv error="+std::to_string(got));return;}
                sceKernelDelayThread(10000);continue;
            }
            if(from.sin_addr.s_addr!=remote.sin_addr.s_addr||from.sin_port!=remote.sin_port){
                sceKernelDelayThread(10000);continue;
            }
            if(got==0||got>int(MaxPacket)){log("invalid or oversized reply ignored");continue;}
            ++replies;
            log("server datagram bytes="+std::to_string(got)+" hex="+hex(packet.data(),unsigned(got)));
        }
        log(replies?"server UDP responded; gameplay login and replication NOT implemented":"no server response before timeout");
    }
public:
    ~Probe(){stop();}
    void stop(){cancel.store(true);if(worker.joinable())worker.join();}
    void start(const std::string& host,int port){
        if(running.exchange(true)){log("join probe already active");return;}
        if(worker.joinable())worker.join();
        cancel.store(false);
        try{worker=std::thread([this,host,port]{
            try{run(host,port);}catch(...){log("probe exception");}
            running.store(false);
        });}catch(...){running.store(false);log("cannot create network worker");}
    }
};
inline Probe probe;
}
