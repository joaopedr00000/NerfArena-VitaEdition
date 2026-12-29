#include "../work/flipendo/vita/NerfGameplay.h"
#include <cassert>

struct Vector
{
    float x, y, z;
    explicit Vector(float value) : Vector(value, value, value) {}
    Vector(float x, float y, float z) : x(x), y(y), z(z) {}
    Vector operator*(float scale) const { return Vector(x * scale, y * scale, z * scale); }
};

int main()
{
    using NerfGameplay::remainingAlongEdge;
    const Vector crease(0.f, 3.f, -4.f);
    const Vector forward = remainingAlongEdge(Vector(1.f, 6.f, -8.f), crease, .5f);
    const Vector reverse = remainingAlongEdge(Vector(-1.f, -6.f, 8.f), crease, .5f);
    assert(forward.x == 0.f && forward.y == 3.f && forward.z == -4.f);
    assert(reverse.x == 0.f && reverse.y == -3.f && reverse.z == 4.f);
    const Vector flipped = remainingAlongEdge(Vector(1.f, 6.f, -8.f), crease * -1.f, .5f);
    assert(flipped.x == forward.x && flipped.y == forward.y && flipped.z == forward.z);
    const Vector across = remainingAlongEdge(Vector(4.f, 0.f, 0.f), crease, 1.f);
    const Vector spent = remainingAlongEdge(crease, crease, 0.f);
    const Vector parallel = remainingAlongEdge(crease, Vector(0.f), 1.f);
    for (const auto& result : {across, spent, parallel})
        assert(result.x == 0.f && result.y == 0.f && result.z == 0.f);
}
