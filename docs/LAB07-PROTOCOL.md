# LAB07 — native multicore validation protocol (source only)

No compilation or automatic runner yet. Do not publish native_lanes by default until the gate passes. B33 normal version remains untouched.

## Stage 1: isolated lanes

A = native_lanes=0, native_walk_origin=0; B = native_lanes=1, native_walk_origin=0. Same executable, no other experimental flags. Two fresh-process blocks ABBA and BAAB (four A, four B). B33 unmodified reference is an additional comparison, not a substitute for the within-binary A arm. Same PM-Amateur arena, four actual bots verified before and during measurement, seed, route/pilot, clocks, GPU/VBO, native 960x544, VSync off, no added 30 FPS cap. No profile switching in a running process (settings cached). 20 seconds warm-up after verified population, 120 seconds and >=1800 measured frames; invalid motion/population/map/clock or incomplete phase excluded, never silently repeated. Four A controls: relative range (max-min)/median <=10%, otherwise investigate drift and repeat a fresh balanced block. No fixed FPS guarantee.

Record per frame (including zero-nav frames) start-to-start frame time, nav inclusive time, nav call count, active-nav p50, fraction of active frames above 8 ms, P95/P99, fraction of all frames above 33.333 ms, FPS, peak and post-travel heap. Record NATIVE_LANES enabled/walk_mode, submitted, worker/main, actual worker IDs, worker_overlap_starts, join_us, blocked_us, fallback_us. Overlap means two worker callbacks in flight; it does not prove both cores were continuously scheduled, nor alone prove speedup. Pair with kernel run-clock samples, measure critical-path savings. Separate main fallback time from blocking wait. For both arms record comparable legacy dispatch/worker timings; A has zero native lane submissions by design. Do not claim increased concurrency based solely on that zero/nonzero difference. Main-thread help is not counted as worker-worker overlap.

Approval: all runs eligible, no crash/AI/graphics/PDA regression, motion_valid=1, actual four bots, compare recoveries, deaths/respawns and firing, inspect screenshots. Reproducible P95/P99 and over33 no worse than control, lower critical-path frametime, worker-worker overlap and useful jobs. Report each run, not best-case selection. No pass if overlap is absent or benefit unproven. With and without optional CapUnlocker separate cohorts, not pooled. Measure GL/worker core-2 contention when CPU3 unavailable. No third game worker.

## Stage 2: walking parity

Separate diagnostic session native_walk_origin=2 with lanes held constant. Exercise combat, ramps, doors/movers, ledges, obstruction, deaths/respawns and travel. Record checked and different including candidate exceptions; require nonzero meaningful coverage and zero mismatch (necessary, not sufficient). Return original result in mode 2. Do not use parity timing as FPS benchmark. Only then compare mode 1 on main vs mode 0, with full behavior validation.

## Stage 3: resumable main-thread search

Target <=8 ms inclusive navigation per frame, per-bot full-search cadence N selected from measured data. Keep current valid route while a replacement is pending. Never fake an answer to synchronous UnrealScript callers, clear working routes or return stale results to meet a cap. Explicitly distinguish mandatory synchronous fallback from budgeted work; log deadline misses. Build a resumable numeric solver and continuation/commit semantics before applying rate limits. Validate goal, node, actor lifetime, map epoch, dimensions, movement and dynamic obstruction on consumption. Preserve script callback order; invalidation invokes original serial path. An unconditional hard cap is not yet achievable if indivisible mandatory queries remain.

## Stage 4: reach snapshots

Only after stage 2 parity and stage 3 contract. Read-only world geometry, relevant pawn/actor properties, dynamic collision index lifetime and explicit origin. No worker UObject mutation, VM, GC or GL. Pure checks batched only when measured cost warrants. Main consumes in original order and rejects invalid snapshot results. Measure endpoint and sweep time separately; no parallel actor ticks.

## Stages 5–7

5. Lightmap snapshot on main -> existing pure effect/shadow/accumulate kernels on workers -> ordered atlas update on main. Preserve light order and mandatory dynamic updates. Measure dispatch and copy costs.
6. Profile specific UnrealScript functions, migrate only hot pure operations with exact outputs and side-effect parity; no parallel VM.
7. Generalized work stealing last; only for eligible jobs with proven benefit. Grain by measured microseconds, not job count. GPU/VBO first; bulk serial or after lane join, no CPU-only mesh regression.

Source prep adds worker-only overlap measurement and separated join times; does not implement the remaining stages, automatic LAB07 runner, or claim measured improvement. No CI trigger on this branch.
