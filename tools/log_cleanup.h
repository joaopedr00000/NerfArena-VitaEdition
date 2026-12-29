#pragma once
#include <string_view>

// Only files owned by this application's logger. Protect current/future
// versions, settings, saves, dumps, and any name not in the exact grammar.
inline bool NerfOldLog(std::string_view name, unsigned current)
{
    if(name=="nerf.log" || name.size()<5 || name.substr(name.size()-4)!=".log") return false;
    name.remove_suffix(4);
    for(std::string_view stem : {"vita-main","nerf","frame-trace","input","menu","gpu"}) {
        if(name.substr(0,stem.size())!=stem) continue;
        auto tail=name.substr(stem.size());
        if(stem!="gpu" && (tail.empty() || tail=="-prev")) return true;
        if(tail.size()<3 || tail.substr(0,2)!="-B") continue;
        tail.remove_prefix(2);
        unsigned build=0;
        size_t digits=0;
        while(!tail.empty() && tail.front()>='0' && tail.front()<='9') {
            if(++digits>6) return false;
            build=build*10+unsigned(tail.front()-'0');
            tail.remove_prefix(1);
        }
        if(!digits || !build || build>=current) return false;
        if(stem=="gpu") return tail=="-stage";
        if(tail.empty() || tail=="-prev") return true;
        // Also recognize numbered duplicate exports of an owned log.
        if(tail.substr(0,5)=="-prev") tail.remove_prefix(5);
        if(tail.size()<2 || tail.front()!='-') return false;
        tail.remove_prefix(1);
        for(char ch:tail) if(ch<'0' || ch>'9') return false;
        return true;
    }
    return false;
}

// Only versioned render profiles and their unfinished installation files.
// B28 recovery markers are still used by later builds.
inline bool NerfOldProfile(std::string_view name, unsigned current)
{
    if (name.substr(0,8)!="render-B") return false;
    name.remove_prefix(8);
    unsigned version=0, digits=0;
    while (!name.empty() && name.front()>='0' && name.front()<='9') {
        if (++digits>6) return false;
        version=version*10+unsigned(name.front()-'0');
        name.remove_prefix(1);
    }
    return version && version<current && (name==".cfg" || name==".cfg.new");
}

inline bool NerfObsolete(std::string_view name, unsigned current)
{
    return NerfOldLog(name,current) || NerfOldProfile(name,current);
}
