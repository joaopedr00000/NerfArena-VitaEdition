#!/usr/bin/env python3
"""Strict frame-budget report. Emulator results are not hardware benchmarks."""
import argparse
import json
import re
import statistics
from pathlib import Path

AVERAGE = re.compile(r"frame (\d+), per frame: engine ([\d.]+) ms, picture ([\d.]+) ms .*?present ([\d.]+) ms")
EXACT = re.compile(r"B(?:12|13|14|15|16|17|18|19) lab: frame=(\d+) n=(\d+) p99_ms=([\d.]+) max_ms=([\d.]+) over_33ms=(\d+) jobs_main=(\d+) jobs_worker1=(\d+) jobs_worker2=(\d+)")
MAP_START = re.compile(r"LoadMap ([^ :]+): start:")
BOT = re.compile(r"(\S+) auto startup begin")
STAGES = ("tick", "draw", "audio", "nav", "gl_wait", "pace")
FIELDS = ("frame", "n", "total_us", "p50_us", "p95_us", "p99_us", "max_us",
          "over_16667", "over_33333", *(stage + "_us" for stage in STAGES))
BUDGET = re.compile(r"\[FRAME_BUDGET\]" + "".join(
    rf"\s+{field}=(?P<{field}>[0-9]{{1,20}})" for field in FIELDS) + r"(?=\s|$)")


RENDER_STAGES = ("bsp", "visibility", "light_join", "opaque", "actors", "translucent", "portals", "hud")
RENDER_COUNTS = ("reused_lists", "atlas_saved", "stream_tris", "work_over_16667", "hud_whole_skipped")
RENDER_FIELDS = ("frame", "n", *(s + "_us" for s in RENDER_STAGES), *RENDER_COUNTS)
RENDER = re.compile(r"\[RENDER_COST\]" + "".join(
    rf"\s+{field}=(?P<{field}>[0-9]{{1,20}})" for field in RENDER_FIELDS) + r"(?=\s|$)")


DETAIL_STAGES = ("pre", "overlays", "post", "canvas_actor")
DETAIL_COUNTS = ("cpu_groups", "cpu_tris", "name_hits", "texels_skipped")
DETAIL_FIELDS = (*(s + "_us" for s in DETAIL_STAGES), *DETAIL_COUNTS)
DETAIL = re.compile("".join(
    rf"\s+{field}=(?P<{field}>[0-9]{{1,20}})" for field in DETAIL_FIELDS) + r"(?=\s|$)")


def summarize_render(rows, expected):
    if not rows:
        return None
    n = 120 * len(rows)
    summary = {
        "frames": n,
        "complete": len(rows) == expected,
        "mean_ms_per_frame": {
            s: sum(row[s + "_us"] for row in rows) / (1000 * n)
            for s in RENDER_STAGES
        },
        "totals": {key: sum(row[key] for row in rows) for key in RENDER_COUNTS},
    }

    if all("pre_us" in row for row in rows):
        # canvas_actor is a nested timer, not a fourth HUD pass.
        summary["detail_ms_per_frame"] = {
            s: sum(row[s + "_us"] for row in rows) / (1000 * n) for s in DETAIL_STAGES
        }
        summary["totals"].update({k: sum(row[k] for row in rows) for k in DETAIL_COUNTS})
    return summary


def read_budget(line):
    match = BUDGET.search(line)
    if not match:
        return None
    block = {field: int(value) for field, value in match.groupdict().items()}
    n = block["n"]
    if n != 120 or block["frame"] < n:
        return None
    # Nearest-rank quantiles constrain both the sum and the late-frame counts.
    ranks = (60, 114, 119, 120)
    times = [block[key] for key in ("p50_us", "p95_us", "p99_us", "max_us")]
    if times[0] <= 0 or times != sorted(times):
        return None
    minimum = maximum = 0
    prev_rank, prev_time = 0, 1
    for rank, time in zip(ranks, times):
        minimum += (rank - prev_rank - 1) * prev_time + time
        maximum += (rank - prev_rank) * time
        for limit in (16667, 33333):
            if (time > limit) != (block[f"over_{limit}"] > n - rank):
                return None
        prev_rank, prev_time = rank, time
    if not (minimum <= block["total_us"] <= maximum and
            block["over_33333"] <= block["over_16667"] <= n):
        return None
    return block


def analyze(text, level="PM-Amateur", fps=30):
    if fps not in (30, 60):
        raise ValueError("fps must be 30 or 60")
    active = menu = False
    bots = set()
    render, pending = [], None
    peak_bots = gaps = consecutive = longest = 0
    averages, exact, budgets = [], [], []
    avg_warmup = exact_warmup = 2
    prev = None
    for line in text.splitlines():
        if "[SESSION] BEGIN " in line:
            active = menu = False
            bots.clear()
            pending = None
        match = MAP_START.search(line)
        if match:
            active = match[1].casefold().removesuffix(".nrf") == level.casefold().removesuffix(".nrf")
            bots.clear()
            avg_warmup = exact_warmup = 2
            consecutive = 0
            prev = pending = None
        match = BOT.search(line)
        if active and match and (fps == 30 or "warbots." in line.casefold()):
            bots.add(match[1])
            peak_bots = max(peak_bots, len(bots))
        if "entering UWindow state" in line:
            menu = True
            consecutive = 0
            prev = pending = None
        if "leaving UWindow state" in line:
            menu = False
            avg_warmup = exact_warmup = 2
            consecutive = 0
            prev = pending = None
        if not (active and len(bots) >= 4 and not menu):
            continue

        if fps == 60:
            # Only pair engine-stage counters with a valid, selected block
            # in this same session. Missing detail cannot change FPS results.
            if "[RENDER_COST]" in line and pending is not None:
                match = RENDER.search(line)
                if match:
                    row = {k: int(v) for k, v in match.groupdict().items()}
                    if (row["frame"] == pending["frame"] and row["n"] == 120 and
                            row["work_over_16667"] <= pending["over_16667"]):
                        detail = DETAIL.match(line, match.end())
                        if detail:
                            values = {k: int(v) for k, v in detail.groupdict().items()}
                            if (values["pre_us"] + values["overlays_us"] + values["post_us"]
                                    == row["hud_us"] and values["cpu_groups"] <= values["cpu_tris"]):
                                row.update(values)
                        render.append(row)
                pending = None
                continue
            # The legacy unlock-to-unlock summaries also appear in B39 logs.
            # Only the start-to-start stream counts 16,667 us deadline misses.
            if "[FRAME_BUDGET]" not in line:
                continue
            block = read_budget(line)
            if block is None:
                gaps += 1
                consecutive = 0
                prev = pending = None
                continue
            frame, n = block["frame"], block["n"]
        else:
            match = AVERAGE.search(line)
            if match:
                if avg_warmup:
                    avg_warmup -= 1
                else:
                    ms = sum(map(float, match.groups()[1:]))
                    if ms > 0:
                        averages.append(1000 / ms)
            match = EXACT.search(line)
            if not match:
                continue
            frame, n = int(match[1]), int(match[2])

        # Skip windows that may cover a map, menu or population transition.
        if exact_warmup:
            exact_warmup -= 1
            continue
        if prev is not None and frame - prev != n:
            gaps += 1
            consecutive = 0
        prev = frame
        if fps == 60:
            pending = block
            budgets.append(block)
            averages.append(n * 1_000_000 / block["total_us"])
        else:
            p99, worst, late = float(match[3]), float(match[4]), int(match[5])
            if n != 120 or not (0 < p99 <= worst and 0 <= late <= n):
                gaps += 1
                consecutive = 0
                continue
            exact.append((p99, worst, late, int(match[6]), int(match[7]), int(match[8])))
        consecutive += n
        longest = max(longest, consecutive)

    n = 120 * (len(exact) + len(budgets))
    result = {
        "bots": peak_bots,
        "combat_blocks": len(averages),
        "median_block_fps": statistics.median(averages) if averages else None,
        "worst_block_fps": min(averages, default=None),
        "measured_frames": n,
        "longest_contiguous_frames": longest,
        "gaps": gaps,
    }
    if fps == 60:
        elapsed = sum(b["total_us"] for b in budgets)
        late = sum(b["over_16667"] for b in budgets)
        return {
            **result,
            "budget_us": 16667,
            "render_cost": summarize_render(render, len(budgets)),
            "measured_fps": n * 1_000_000 / elapsed if elapsed else None,
            "over_16_667ms": late if n else None,
            "over_33_333ms": sum(b["over_33333"] for b in budgets) if n else None,
            "max_ms": max(b["max_us"] for b in budgets) / 1000 if n else None,
            "worst_block_p95_ms": max(b["p95_us"] for b in budgets) / 1000 if n else None,
            "worst_block_p99_ms": max(b["p99_us"] for b in budgets) / 1000 if n else None,
            # Navigation and GL wait are nested times. Do not sum them into the frame.
            "mean_ms_per_frame": {
                stage: sum(b[stage + "_us"] for b in budgets) / (1000 * n)
                for stage in STAGES
            } if n else None,
            "passes_frame_budget": longest >= 1800 and late == 0 and gaps == 0,
        }
    late = sum(x[2] for x in exact)
    worst = max((x[1] for x in exact), default=None)
    return {
        **result,
        "over_33_333ms": late if n else None,
        "max_ms": worst,
        "worst_block_p99_ms": max((x[0] for x in exact), default=None),
        "jobs": [sum(x[i] for x in exact) for i in (3, 4, 5)],
        "passes_frame_budget": longest >= 1800 and late == 0 and gaps == 0 and worst is not None and worst <= 1000/30,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("log", type=Path)
    p.add_argument("--level", default="PM-Amateur")
    p.add_argument("--fps", type=int, choices=(30, 60), default=30,
                   help="30 uses legacy unlock summaries. 60 requires B39 or newer FRAME_BUDGET samples.")
    a = p.parse_args()
    result = analyze(a.log.read_text(errors="replace"), a.level, a.fps)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passes_frame_budget"] else 1)
