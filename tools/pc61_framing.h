#pragma once
#include <string>
#include <algorithm>
namespace NerfPC61 {
constexpr size_t maxQueue=65536;
inline bool append(std::string& q,const char* b,size_t n){if(n>maxQueue-q.size())return false;q.append(b,n);return true;}
inline bool takeLine(std::string& q,std::string& out){auto i=q.find('\n');if(i==std::string::npos)return false;out=q.substr(0,i);q.erase(0,i+1);if(!out.empty()&&out.back()=='\r')out.pop_back();return true;}
inline std::string takeText(std::string& q,size_t n){n=std::min(n,q.size());std::string s=q.substr(0,n);q.erase(0,n);return s;}
}
