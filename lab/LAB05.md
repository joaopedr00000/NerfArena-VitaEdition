# LAB05 — B30 first isolation pass

Based on B29-HudRefPerformance with LAB03 automatic native-input pilot. Installs under the existing separate NERFLAB01 title ID, using existing ux0:data/nerflab/game assets. New configuration render-LAB05.cfg, logs nerf-lab05.log and lab05-results.csv. Back up LAB04 results before installing; no normal game update and no public release.

Five 300-second measured phases, each preceded by 20-second warmup, same map PM-Amateur, four bots and seed. A/B control anchors bracket the experiments.

| Phase | Change |
| --- | --- |
| B29_CONTROL_A | B29 code, same common laboratory instrumentation |
| NAV_STATIC_CACHE_RESTORED | Restore exact immutable BSP sweep and ray caches inadvertently gated off by B29 nav_detail=0. Dynamic collisions still evaluated. No hard interruption or stale bot route reuse. |
| CPU_MESH_WORKERS | Cg mesh off, CPU mesh threshold and chunk 32, target 30 us. Tests CPU worker alternative versus GPU path, not a pure scheduler-only change. |
| SMALL_EXACT_VBO | Admit byte-identical programmable mesh payloads with 12 rather than 24 vertices. All drawing still happens. This is an exploratory VBO test, not a full overlay submission cache and not limited to first-person weapon. |
| B29_CONTROL_B | Repeat control to reveal drift and cache warming. |

All profiles run at native 960x544, no AA, original bots and PDA, section timers off, no clock changes. Existing guarded GPU paths retained. Frame-level metrics remain on equally across profiles. Clock and scene comparability must be checked from logs. Same-process cache state can carry over; repeat control helps identify but does not eliminate that confound. Motion validity is part of the CSV.

Additional LAB05_DETAIL log records per-phase median navigation on frames with navigation, count above 8 ms, overlay median and mean, mesh worker batch/job counts, and VBO hits. Worker claims are not physical CPU percentages or face counts. Quantile resolution 0.5 ms. VBO hits are global to programmable mesh path.

35-minute active-process deadline checked between frames, at most one map retry per phase, no endless endurance or automatic process restart. A hard engine hang cannot be interrupted by a frame-loop deadline. Partial phase is excluded on stop; completed rows retained. Resume intentionally disabled, so a new run rotates the results.

Not implemented: hard navigation scheduling, cross-frame route reuse, true overlay submission cache, script changes, new workload scheduler, memory flush, or combined profile. These must follow actual isolated measurements and visual/gameplay parity tests. No claims of improved FPS or physical validation before logs.
