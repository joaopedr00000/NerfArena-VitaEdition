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
    void echo(std::string host,int port) {
        using namespace NerfPC61;
        using namespace NerfWire65;
        uint32_t ip=0;
        if(port<1||port>65535||!resolve(host,ip)||!labAddress(sceNetNtohl(ip))){
            log("echo requires an explicit private IPv4 endpoint");return;
        }
        Socket s{open(SCE_NET_SOCK_DGRAM)};
        if(s.fd<0){log("echo socket failed");return;}
        const int local=bind(s.fd,0,false);
        if(local<0){log("echo bind failed");return;}
        auto remote=address(ip,sceNetHtons(uint16_t(port)));
        log("echo bound port="+std::to_string(local)+" remote="+host+":"+std::to_string(port));
        unsigned received=0, sentCount=0;
        for(unsigned seq=0;seq<5&&!cancel.load();++seq){
            std::array<uint8_t,16> packet{{'N','A','B','E','C','H','O','1'}};
            const uint64_t begin=sceKernelGetSystemTimeWide();
            for(unsigned i=0;i<8;++i)packet[8+i]=uint8_t(begin>>(i*8));
            const int sent=sceNetSendto(s.fd,packet.data(),packet.size(),0,sa(remote),sizeof(remote));
            if(sent!=int(packet.size())){log("echo send failed="+std::to_string(sent));break;}
            ++sentCount;
            while(!cancel.load()&&sceKernelGetSystemTimeWide()-begin<1000000){
                std::array<uint8_t,64> rx{};
                SceNetSockaddrIn from{};unsigned len=sizeof(from);
                const int got=sceNetRecvfrom(s.fd,rx.data(),rx.size(),0,sa(from),&len);
                if(got<0&&!pending(got)){log("echo recv failed="+std::to_string(got));return;}
                if(got==int(packet.size())&&from.sin_addr.s_addr==remote.sin_addr.s_addr&&
                   from.sin_port==remote.sin_port&&std::equal(packet.begin(),packet.end(),rx.begin())){
                    ++received;log("echo seq="+std::to_string(seq)+" rtt_us="+
                      std::to_string(sceKernelGetSystemTimeWide()-begin));break;
                }
                sceKernelDelayThread(1000);
            }
            if(!cancel.load())sceKernelDelayThread(100000);
        }
        log("echo result sent="+std::to_string(sentCount)+" received="+std::to_string(received)+
            " (transport only, not gameplay)");
    }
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
        const int local=bind(s.fd,0,false);
        if(local<0){log("game UDP bind failed");return;}
        log("game UDP bound port="+std::to_string(local)+" remote="+host+":"+std::to_string(port));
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
    void start(const std::string& host,int port,bool echoOnly=false){
        if(running.exchange(true)){log("join probe already active");return;}
        if(worker.joinable())worker.join();
        cancel.store(false);
        try{worker=std::thread([this,host,port,echoOnly]{
            try{if(echoOnly)echo(host,port);else run(host,port);}catch(...){log("probe exception");}
            running.store(false);
        });}catch(...){running.store(false);log("cannot create network worker");}
    }
};
inline Probe probe;
}
