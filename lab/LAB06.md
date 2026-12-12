# LAB06 — B31 optimization and local multiplayer load proxy

Independent NERFLAB01 installation (01.05), uses existing private game assets. Native 960x544, B30 small exact VBO and GPU path, original bots and PDA, no clock changes. No network traffic or remote peers. Counts are requested through original InitialBots property on map reload, not real mid-match joins. More bots model local AI/render/simulation stress, not client replication or actual online capacity.

19 phases, 120 seconds of measurement + 20 seconds warmup each. 38 measured minutes; 55-minute active-process cap checked between frames, at most one map retry per phase; no indefinite retries and no automatic resume. Hard hangs cannot be interrupted by this cap. Completed CSV rows retained on failure.

1. B30 control at four bots.
2. Navigation: 8 vs 4 entries for exact graph/seed numeric route cache; skip optional admission/copy after 8 ms. No stale routes, no hard pathfinding deadline or throttle.
3. Light: skip optional exact light-effect cache stores after 3 ms accumulated pure-effect time per frame; never defer lighting or return stale lightmaps. This does not hard-cap all lightmap generation.
4. Asset: learned HUD prewarm during map load, up to 32 MiB export bytes (B30 baseline 24 MiB) and 2 seconds between exports, skip oversized entries; not an asynchronous engine object loader.
5. Overlays: most-recent-first exact VBO lookup for programmable geometry, all rendering and callbacks preserved; not a full overlay cache.
6. Script: enlarge exact VM function front cache from 256 to 1024, existing invalidation, no AI or bytecode changes.
7. Workload: lower thresholds for already-safe light effects/accumulation and numeric route worker, GPU unchanged. Not a new general work-stealing scheduler.
8. Memory: release owned whole-file cache at existing travel boundary, log bytes before/after. No package or save deletion. Not full renderer/cache flush.
9. B30 repeat control at four bots.
10. Combined exploratory B31 flags at four bots (not preapproved).
11–17. Combined B31 requested counts 0, 2, 4, 6, 8, 12, 16 bots (plus local player). Actual population is sampled at 120-frame intervals; unsupported counts are invalid. 
18–19. B30 controls at 8 and 16 bots.

Outputs ux0:data/nerflab/lab06-results.csv and nerf-lab06.log. Only rows with eligible=1 (motion_valid and sampled population_valid) may enter FPS comparisons. Retain invalid rows for diagnosis, no automatic forced movement or retries to manufacture validity. Compare FPS, p95/p99, over33, nav median among active frames, HUD/overlay cost, CPU thread run time, worker jobs, VBO hits, light cache admission skips, file I/O, heap and visual/AI parity. Compare equal populations, same clocks and route. Same-process caches can carry over, combat is not exactly deterministic. Do not treat combined runs as approved improvements. Physical Vita testing needed; no network claim, no public release.
