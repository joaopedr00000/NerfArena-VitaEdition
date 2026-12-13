#include "frame_window.h"
#include <cassert>
#include <string>

int main() {
    NerfFrameWindow window;
    char report[512];
    for (int i = 120; i >= 1; --i)
        assert(window.Add(i * 1000, {1,2,3,4,5,6}) == (i == 1));
    window.Finish(120, report);
    assert(std::string(report) ==
        "frame=120 n=120 total_us=7260000 p50_us=60000 p95_us=114000 p99_us=119000 "
        "max_us=120000 over_16667=104 over_33333=87 tick_us=120 draw_us=240 "
        "audio_us=360 nav_us=480 gl_wait_us=600 pace_us=720");
    for (int i = 1; i <= 120; ++i)
        assert(window.Add(16667, {}) == (i == 120));
    window.Finish(240, report);
    assert(std::string(report) ==
        "frame=240 n=120 total_us=2000040 p50_us=16667 p95_us=16667 p99_us=16667 "
        "max_us=16667 over_16667=0 over_33333=0 tick_us=0 draw_us=0 "
        "audio_us=0 nav_us=0 gl_wait_us=0 pace_us=0");
}
