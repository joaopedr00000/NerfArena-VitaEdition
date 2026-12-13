#pragma once
#include <cmath>
#include <cstring>

// Only the OpenAL device accesses these values, under its existing alMutex.
// Forward invalid inputs each time so the driver still performs validation.
namespace NerfAudio {
struct Position {
    float xyz[3]{};
    bool valid = false;

    bool Update(float x, float y, float z) {
        const float next[3] = {x, y, -z}; // UE to OpenAL coordinates
        if (valid && std::memcmp(xyz, next, sizeof(next)) == 0)
            return false;
        std::memcpy(xyz, next, sizeof(next));
        valid = std::isfinite(x) && std::isfinite(y) && std::isfinite(z);
        return true;
    }
};

struct Gain {
    float value = 0.0f;
    bool valid = false;

    bool Update(float next) {
        if (valid && std::memcmp(&value, &next, sizeof(next)) == 0)
            return false;
        value = next;
        valid = std::isfinite(next) && next >= 0.0f;
        return true;
    }
};
}
