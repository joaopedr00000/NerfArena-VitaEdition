#include "nerf_audio_cache.h"
#include <cassert>
#include <limits>

int main() {
    NerfAudio::Position source, other;
    NerfAudio::Gain gain;
    int uploads = 0, gains = 0;
    for (int frame = 0; frame < 120; ++frame) {
        uploads += source.Update(0, 0, 0);
        gains += gain.Update(0);
    }
    assert(uploads == 1 && gains == 1);
    assert(other.Update(0, 0, 0));
    assert(source.Update(1, 0, 0));
    assert(source.Update(1, 2, 0));
    assert(source.Update(1, 2, 3));
    assert(source.xyz[0] == 1 && source.xyz[1] == 2 && source.xyz[2] == -3);
    assert(!source.Update(1, 2, 3));
    assert(gain.Update(0.5f) && !gain.Update(0.5f));
    source.valid = gain.valid = false; // device reopen
    assert(source.Update(1, 2, 3) && gain.Update(0.5f));
    const float inf = std::numeric_limits<float>::infinity();
    for (int i = 0; i < 2; ++i) {
        assert(source.Update(1, 2, inf));
        assert(gain.Update(inf));
    }
    assert(gain.Update(-1) && gain.Update(-1));
    assert(source.Update(1, 2, 3) && gain.Update(0.5f));
}
