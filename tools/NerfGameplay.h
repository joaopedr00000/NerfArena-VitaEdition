#pragma once
#include <algorithm>
#include <cmath>

namespace NerfGameplay {
// Stable menu numbers, independent of the order returned by the filesystem.
inline const char* arena(int id) {
    static constexpr const char* maps[] = {
        "", "PM-Amateur", "PM-Sequoia", "PM-Orbital", "PM-Barracuda",
        "PM-Asteroid", "PM-Sky", "PM-Luna", "PM-Champion",
        "AR-Sequoia", "AR-Orbital", "AR-Barracuda", "AR-Asteroid", "AR-Sky", "AR-Luna",
        "SH-Sequoia", "SH-Orbital", "SH-Barracuda", "sh-asteroid", "SH-Sky", "SH-Luna",
        "PMX-Orbital", "PMX-Asteroid", "PMX-Luna", "PMX2-Luna",
        "PM-Tut", "AR-Tut", "SH-Tut"
    };
    return id > 0 && id < int(sizeof(maps)/sizeof(*maps)) ? maps[id] : "";
}
// Native HUD texture indices. Slot 0 and scripted weapons keep their own HUD.
constexpr int reticles[] = {-1, 0, 1, 4, 5, 2, 3, 4, 0, 1, 5};
inline int reticle(int slot, int old, bool owns, int preferred) {
    if (owns || old < 0 || old >= 6 || slot < 1 || slot > 10 ||
        preferred < 0 || preferred >= 6) return old;
    return preferred;
}
inline float arrivalSquared(float speedSquared, float radius) {
    // Compare squared distances to (speed * seconds)^2, within a collision radius.
    const float minimum = std::max(1.f, radius * 0.75f);
    return std::max(minimum * minimum, speedSquared * .05f * .05f);
}
inline float slideSpeed(float speed, float accel, float dt, float cap) {
    return std::clamp(speed + accel * dt, -cap, cap);
}
// The approach is in zone 4, before either of the two AccelTriggers.
inline bool approach(float x,float y,float z,int zone) {
    return zone==4 && x>-1150 && x<32 && y>-350 && y<1150 &&
           z < -850 && z > -3340;
}
inline bool downhill(float y,float gravityY,float vy) {
    return y > 900.f && y < 6100.f && gravityY > 0.f && vy >= 0.f;
}
inline float glide(float vy,float dt,float cap) {
    return slideSpeed(std::max(320.f,vy),500.f,dt,cap);
}
inline float tangentSpeed(float dy,float dz,float dt,float forward,float cap) {
    const float along=dt>.00001f ? std::sqrt(dy*dy+dz*dz)/dt : 0.f;
    return std::min(cap,std::max(along,forward));
}
inline float steer(float x,float vx,float dt) {
    const float target=std::clamp((-560.f-x)*2.1f,-540.f,540.f);
    return vx+std::clamp(target-vx,-1900.f*dt,1900.f*dt);
}
inline float raiseOffset(float seconds, int durationMs) {
    if (durationMs <= 0) return 0;
    float t = std::clamp(seconds * 1000.f / durationMs, 0.f, 1.f);
    return 1.f - t * t * (3.f - 2.f * t);
}
inline int touchSlot(int x, int y) {
    return x >= 0 && x < 1920 && y >= 0 && y < 112 ? x / 192 + 1 : 0;
}
}
