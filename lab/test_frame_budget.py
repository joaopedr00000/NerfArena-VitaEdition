import unittest
from frame_budget import analyze

def start(level='PM-Amateur'):
    return f'LoadMap {level}.nrf: start:\n'+'\n'.join(f'WarBots.B{i}: {level}.B{i} auto startup begin' for i in range(4))+'\n'

def blocks(count, worst=33.2, late=0, start_frame=121):
    return '\n'.join(f'B13 lab: frame={start_frame+120*i} n=120 p99_ms=30 max_ms={worst} over_33ms={late} jobs_main=10 jobs_worker1=10 jobs_worker2=10' for i in range(count))+'\n'

class FrameBudgetTest(unittest.TestCase):
    def test_pass(self): self.assertTrue(analyze(start()+blocks(17))['passes_frame_budget'])
    def test_too_short(self): self.assertFalse(analyze(start()+blocks(16))['passes_frame_budget'])
    def test_late(self): self.assertFalse(analyze(start()+blocks(17,34,1))['passes_frame_budget'])
    def test_gap(self): self.assertFalse(analyze(start()+blocks(9)+blocks(10,start_frame=1501))['passes_frame_budget'])
    def test_menu(self): self.assertFalse(analyze(start()+blocks(11)+'entering UWindow state\n'+blocks(15,start_frame=1441)+'leaving UWindow state\n'+blocks(11,start_frame=3241))['passes_frame_budget'])
    def test_other_map(self): self.assertFalse(analyze(start()+blocks(5)+start('Other')+blocks(30,start_frame=721))['passes_frame_budget'])
    def test_alternate_map(self): self.assertTrue(analyze(start('Other')+blocks(17),'Other')['passes_frame_budget'])


def budget_blocks(count, first=120, duration=16667, worst=None):
    worst = duration if worst is None else worst
    late = 119 * (duration > 16667) + (worst > 16667)
    slow = 119 * (duration > 33333) + (worst > 33333)
    return "".join(
        f"[mono_us=123] [FRAME_BUDGET] frame={first + i*120} n=120 "
        f"total_us={119*duration + worst} p50_us={duration} p95_us={duration} "
        f"p99_us={duration} max_us={worst} over_16667={late} over_33333={slow} "
        "tick_us=360000 draw_us=480000 audio_us=120000 nav_us=60000 gl_wait_us=12000 pace_us=0\n"
        for i in range(count)
    )


class FrameBudget60Test(unittest.TestCase):
    def test_boundary_and_warmup(self):
        log = start() + budget_blocks(2, duration=50000) + blocks(18, 100, 20) + budget_blocks(15, 360)
        result = analyze(log, fps=60)
        self.assertTrue(result["passes_frame_budget"])
        self.assertEqual(result["measured_frames"], 1800)
        self.assertEqual(result["max_ms"], 16.667)
        self.assertEqual(result["worst_block_p95_ms"], 16.667)
        self.assertEqual(result["worst_block_p99_ms"], 16.667)
        self.assertEqual(result["over_16_667ms"], 0)
        self.assertAlmostEqual(result["measured_fps"], 1_000_000 / 16667)
        self.assertEqual(result["mean_ms_per_frame"], {
            "tick": 3.0, "draw": 4.0, "audio": 1.0, "nav": .5, "gl_wait": .1, "pace": 0.0,
        })

    def test_no_legacy_substitution(self):
        result = analyze(start() + blocks(20), fps=60)
        self.assertFalse(result["passes_frame_budget"])
        self.assertEqual(result["measured_frames"], 0)
        self.assertIsNone(result["measured_fps"])
        self.assertIsNone(result["mean_ms_per_frame"])

    def test_weighted_fps_and_late_counts(self):
        log = start() + budget_blocks(16) + budget_blocks(1, 2040, duration=30000, worst=33334)
        result = analyze(log, fps=60)
        self.assertFalse(result["passes_frame_budget"])
        self.assertEqual(result["over_16_667ms"], 120)
        self.assertEqual(result["over_33_333ms"], 1)
        self.assertEqual(result["worst_block_p95_ms"], 30)
        self.assertAlmostEqual(result["measured_fps"], 1800e6 / (1680 * 16667 + 119 * 30000 + 33334))

    def test_single_late_frame(self):
        result = analyze(start() + budget_blocks(16) + budget_blocks(1, 2040, worst=16668), fps=60)
        self.assertFalse(result["passes_frame_budget"])
        self.assertEqual(result["over_16_667ms"], 1)
        self.assertEqual(result["over_33_333ms"], 0)

    def test_requires_distinct_bot_startups_in_target_map(self):
        for prefix in (start("Other"), start().replace("WarBots.", "NPC."),
                       start().replace("PM-Amateur.B3", "PM-Amateur.B1"), start() + start("Other")):
            with self.subTest(prefix=prefix):
                self.assertEqual(analyze(prefix + budget_blocks(17), fps=60)["measured_frames"], 0)

    def test_no_continuity_across_transitions(self):
        for boundary in (start(), "entering UWindow state\n" + budget_blocks(20) + "leaving UWindow state\n"):
            log = start() + budget_blocks(11) + boundary + budget_blocks(11, 1440)
            result = analyze(log, fps=60)
            self.assertFalse(result["passes_frame_budget"])
            self.assertEqual(result["longest_contiguous_frames"], 1080)
            self.assertEqual(result["measured_frames"], 2160)

    def test_rejects_gaps_even_after_sufficient_frames(self):
        log = start() + budget_blocks(17) + budget_blocks(1, 2280)
        result = analyze(log, fps=60)
        self.assertFalse(result["passes_frame_budget"])
        self.assertEqual(result["gaps"], 1)

    def test_malformed_blocks_fail_closed(self):
        for old, new in (("n=120", "n=60"), ("p95_us=16667", "p95_us=17000"),
                         ("over_16667=0", "over_16667=1"), ("pace_us=0", ""),
                         ("total_us=2000040", "total_us=3000000")):
            with self.subTest(old=old):
                log = start() + budget_blocks(17) + budget_blocks(1, 2160).replace(old, new)
                result = analyze(log, fps=60)
                self.assertFalse(result["passes_frame_budget"])
                self.assertEqual(result["gaps"], 1)


if __name__ == "__main__":
    unittest.main()
