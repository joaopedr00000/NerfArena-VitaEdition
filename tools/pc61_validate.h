#pragma once
#include <array>
#include <cstdint>
#include <string>
#include <string_view>
#include <algorithm>
namespace NerfPC61 {
// GameSpy v0 server-list challenge/response, not a CD-key or licence check.
// Protocol reference: Luigi Auriemma's GSMSALG 0.3.3; independent C++ implementation.
// Public game identifier key: AdmiralCurtiss/nintendo_dwc_emulator gslist.cfg.
inline std::string validate(std::string_view challenge,std::string_view game){
 if(game!="nerfarena"||challenge.empty()||challenge.size()>65||challenge.find('\0')!=std::string_view::npos)return {};
 constexpr std::string_view key="zEh7ir", alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 std::array<unsigned char,256> box{};for(unsigned i=0;i<box.size();++i)box[i]=static_cast<unsigned char>(i);
 unsigned j=0;for(unsigned i=0;i<box.size();++i){j=(j+box[i]+static_cast<unsigned char>(key[i%key.size()]))&255;std::swap(box[i],box[j]);}
 std::array<unsigned char,66> out{};unsigned x=0,y=0;
 for(size_t i=0;i<challenge.size();++i){unsigned c=static_cast<unsigned char>(challenge[i]);x=(x+c+1)&255;y=(y+box[x])&255;unsigned lookup=(box[x]+box[y])&255;std::swap(box[x],box[y]);out[i]=static_cast<unsigned char>(c^box[lookup]);}
 std::string result;
 for(size_t i=0;i<challenge.size();i+=3){unsigned n=(unsigned(out[i])<<16)|(unsigned(out[i+1])<<8)|out[i+2];for(int k=18;k>=0;k-=6)result+=alphabet[(n>>k)&63];}
 return result;
}
}
