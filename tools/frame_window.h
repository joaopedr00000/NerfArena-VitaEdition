#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>

// Engine thread only. Times between consecutive game-loop starts include
// pre-input pacing. Navigation and GL waits are nested, not extra stages.
struct NerfFrameWindow {
    using Time = std::uint64_t;
    struct Cost {
        Time tick, draw, audio, nav, glWait, pace;
    };
    Time samples[120]{};
    Time total = 0;
    Cost sum{};
    unsigned n = 0, over60 = 0, over30 = 0;

    bool Add(Time elapsed, Cost cost) {
        samples[n++] = elapsed;
        total += elapsed;
        over60 += elapsed > 16667;
        over30 += elapsed > 33333;
        sum.tick += cost.tick;
        sum.draw += cost.draw;
        sum.audio += cost.audio;
        sum.nav += cost.nav;
        sum.glWait += cost.glWait;
        sum.pace += cost.pace;
        return n == 120;
    }

    // Format only once per block. Nearest ranks 60, 114 and 119 of 120.
    void Finish(Time frame, char (&line)[512]) {
        std::sort(samples, samples + 120);
        using U = unsigned long long;
        std::snprintf(line, sizeof(line),
            "frame=%llu n=120 total_us=%llu p50_us=%llu p95_us=%llu p99_us=%llu "
            "max_us=%llu over_16667=%u over_33333=%u tick_us=%llu draw_us=%llu "
            "audio_us=%llu nav_us=%llu gl_wait_us=%llu pace_us=%llu",
            U(frame), U(total), U(samples[59]), U(samples[113]), U(samples[118]),
            U(samples[119]), over60, over30, U(sum.tick), U(sum.draw), U(sum.audio),
            U(sum.nav), U(sum.glWait), U(sum.pace));
        total = n = over60 = over30 = 0;
        sum = {};
    }
};
