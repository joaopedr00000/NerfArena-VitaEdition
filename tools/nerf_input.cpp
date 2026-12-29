// Native Vita input adapter, independent of SDL joystick enumeration.
// SDL remains responsible for window/display and keyboard events.
#include "sdl2_display_window.h"
#include "VitaConfig.h"
#include "NerfGameplay.h"
#include <psp2/ctrl.h>
#include <psp2/touch.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <array>

bool VitaMenuMouse = false;
bool VitaWandDrawing = false; // compatibility symbol for the linked Flipendo code
namespace {
std::array<bool,256> held{};
double cx=480, cy=272, remx=0, remy=0;
Uint32 lastTicks=0;
bool started=false;
unsigned lastButtons=0;
int samples=0;
bool looking=false;
bool lastMenu=false;
void trace(const char* what,int a,int b,int c,int d) {
    if (auto* f=std::fopen(VITA_DATA_ROOT "/input.log","a")) {
        std::fprintf(f,"%s %d %d %d %d\n",what,a,b,c,d);
        std::fclose(f);
    }
}
double axis(unsigned value) {
    const double v=(static_cast<int>(value)-128)/127.0;
    const double mag=std::abs(v);
    if(mag<0.16) return 0;
    return std::copysign(std::min(1.0,(mag-0.16)/0.84),v);
}
Point point(SDL2DisplayWindow* w) {
    const double scale=std::max(0.01,double(w->GetDpiScale()));
    return Point(cx/scale,cy/scale);
}
void dispatch(SDL2DisplayWindow* w,InputKey key,bool pressed) {
    unsigned i=static_cast<unsigned>(key);
    if(i>=held.size() || held[i]==pressed) return;
    held[i]=pressed;
    if(key==InputKey::LeftMouse || key==InputKey::RightMouse) {
        if(pressed) w->WindowHost->OnWindowMouseDown(point(w),key);
        else w->WindowHost->OnWindowMouseUp(point(w),key);
    } else {
        if(pressed) w->WindowHost->OnWindowKeyDown(key);
        else w->WindowHost->OnWindowKeyUp(key);
    }
    trace("key",i,pressed,0,0);
}
}
void VitaPollPad() {
    auto& windows=SDL2DisplayWindow::WindowList;
    auto* w=windows.empty()?nullptr:windows.begin()->second;
    if(!w || !w->WindowHost) return;
    int width=960,height=544;
    SDL_GetWindowSize(w->Handle.window,&width,&height);
    if(width<=0 || height<=0) return;
    Uint32 now=SDL_GetTicks();
    if(!started) {
        started=true;
        cx=width/2.0; cy=height/2.0;
        lastTicks=now;
        const int ctrl=sceCtrlSetSamplingMode(SCE_CTRL_MODE_ANALOG_WIDE);
        const int touch=sceTouchSetSamplingState(SCE_TOUCH_PORT_FRONT,SCE_TOUCH_SAMPLING_STATE_START);
        std::remove(VITA_DATA_ROOT "/input-prev.log");
        std::rename(VITA_DATA_ROOT "/input.log",VITA_DATA_ROOT "/input-prev.log");
        trace("native-init",ctrl,touch,width,height);
    }
    const double dt=std::min((now-lastTicks)/1000.0,0.1);
    lastTicks=now;
    SceCtrlData pad{};
    const int result=sceCtrlPeekBufferPositive(0,&pad,1);
    std::array<bool,256> want{};
    auto set=[&](InputKey k,bool on){ if(on) want[static_cast<unsigned>(k)]=true; };
    if(result>0) {
        const unsigned b=pad.buttons;
        if(samples++<8 || b!=lastButtons) trace("pad",b,pad.lx | (pad.ly<<8),pad.rx | (pad.ry<<8),result);
        lastButtons=b;
        const double lx=axis(pad.lx),ly=axis(pad.ly),rx=axis(pad.rx),ry=axis(pad.ry);
        const bool menu=VitaMenuMouse;
        if(menu!=lastMenu) {
            lastMenu=menu;
            remx=remy=0;
            trace("menu",menu,0,0,0);
        }
        set(InputKey::Escape,b&SCE_CTRL_START);
        set(InputKey::Tab,b&SCE_CTRL_SELECT);
        // UWindow menu controls use a software mouse, not keyboard focus.
        set(InputKey::Up,!menu&&(b&SCE_CTRL_UP));
        set(InputKey::Down,!menu&&(b&SCE_CTRL_DOWN));
        set(InputKey::Escape,menu&&(b&SCE_CTRL_CIRCLE));
        set(InputKey::W,!menu&&ly<-.35);
        set(InputKey::S,!menu&&ly>.35);
        set(InputKey::A,!menu&&lx<-.35);
        set(InputKey::D,!menu&&lx>.35);
        set(InputKey::Space,!menu&&(b&SCE_CTRL_CROSS));
        set(InputKey::Ctrl,!menu&&(b&SCE_CTRL_CIRCLE));
        set(InputKey::LeftMouse,menu?(b&SCE_CTRL_CROSS)||(b&SCE_CTRL_RTRIGGER):b&SCE_CTRL_RTRIGGER);
        set(InputKey::RightMouse,!menu&&(b&SCE_CTRL_LTRIGGER));
        set(InputKey::Joy1,!menu&&(b&SCE_CTRL_TRIANGLE));
        set(InputKey::Joy2,!menu&&(b&SCE_CTRL_SQUARE));
        set(InputKey::Joy3,!menu&&(b&SCE_CTRL_LEFT));
        set(InputKey::Joy4,!menu&&(b&SCE_CTRL_RIGHT));
        static const bool shortcuts=VitaConfigInt("touch_weapons",1)!=0;
        static bool heldTouch=false;
        if(shortcuts && !menu) {
            SceTouchData touch{};
            if(sceTouchPeek(SCE_TOUCH_PORT_FRONT,&touch,1)>0) {
                if(touch.reportNum && !heldTouch) {
                    int slot=NerfGameplay::touchSlot(touch.report[0].x,touch.report[0].y);
                    if(slot) set(static_cast<InputKey>('0'+slot%10),true);
                }
                heldTouch=touch.reportNum!=0;
            }
        } else heldTouch=true;
        if(menu) {
            double mx=rx!=0 ? rx : lx;
            double my=ry!=0 ? ry : ly;
            if(b&SCE_CTRL_LEFT) mx=-1;
            if(b&SCE_CTRL_RIGHT) mx=1;
            if(b&SCE_CTRL_UP) my=-1;
            if(b&SCE_CTRL_DOWN) my=1;
            cx=std::clamp(cx+mx*520*dt,0.0,double(width-1));
            cy=std::clamp(cy+my*520*dt,0.0,double(height-1));
            // Synchronize the native pointer before dispatching a mouse click.
            w->WindowHost->OnWindowMouseMove(point(w));
            SceTouchData touch{};
            if(sceTouchPeek(SCE_TOUCH_PORT_FRONT,&touch,1)>0 && touch.reportNum>0) {
                cx=std::clamp(touch.report[0].x*width/1920.0,0.0,double(width-1));
                cy=std::clamp(touch.report[0].y*height/1088.0,0.0,double(height-1));
                w->WindowHost->OnWindowMouseMove(point(w));
                set(InputKey::LeftMouse,true);
            }
        } else {
            const double speed=1350.0*std::clamp(VitaConfigInt("camera_speed",100),25,400)/100.0;
            remx+=rx*std::sqrt(std::abs(rx))*speed*dt;
            remy-=ry*std::sqrt(std::abs(ry))*speed*dt;
            const int dx=int(remx),dy=int(remy);
            remx-=dx; remy-=dy;
            if(dx||dy) w->WindowHost->OnWindowRawMouseMove(dx,dy);
            const bool moving=rx!=0 || ry!=0;
            if(moving!=looking) {
                looking=moving;
                trace("look",moving,dx,dy,0);
            }
        }
    } else if(samples++<8) trace("pad-error",result,0,0,0);
    for(unsigned i=0;i<want.size();++i) dispatch(w,static_cast<InputKey>(i),want[i]);
}
bool VitaKeyHeld(InputKey k) { const unsigned i=static_cast<unsigned>(k); return i<held.size() && held[i]; }
void VitaPadCursorMoved(int x,int y) { cx=x;cy=y; }
// Native polling owns all Vita buttons; suppress SDL duplicates.
void VitaPadButton(SDL2DisplayWindow*,int,bool) {}
