#include "gameplay59.h"
#include <cassert>
#include <cstdio>
struct V{float x,y,z; V operator-(const V& a)const{return {x-a.x,y-a.y,z-a.z};}};
int main(){
 using namespace NerfGameplay59;
 assert(SecretShot("Secret Shot II") && SecretShot("NerfSecretShot") && !SecretShot("Ballzooka"));
 V out{};assert(ForwardConvergence(V{20,10,-4},V{100,0,0},V{1,0,0},out));
 assert(out.x==80 && out.y==-10 && out.z==4);
 assert(!ForwardConvergence(V{20,0,0},V{5,0,0},V{1,0,0},out));
 assert(!ForwardConvergence(V{},V{NAN,0,0},V{1,0,0},out));
 Slide s;assert(s.landingZ(-900)==-900);
 s.contact(.5f,80,-900);assert(s.recent()&&s.landingZ(-900)==-80);
 s.tick(.08f);assert(!s.recent()&&s.landingZ(-900)==-900);
 s.contact(.5f,80,-900);s.contact(.5f,500,-900);
 assert(!s.recent()&&s.landingZ(-900)==-900);
 s.contact(0,0,-900);assert(!s.recent());
 s.contact(.5f,80,10);assert(!s.recent());
 puts("B59 convergence, slide contact expiry, hard fall and weapon scope passed");
}
