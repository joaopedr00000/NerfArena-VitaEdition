# Nerf Arena Blast — experimental version 00.30

Normal gameplay build, same title ID NERF00001 and data directory as B29. Install NerfArena-Vita.vpk over the existing game. Original game assets remain required; no assets, saves or configuration files from older versions are deleted. New profile: ux0:data/nerfvita/render-B30.cfg. Log: ux0:data/nerfvita/nerf-B30.log.

Changes relative to B29: exact programmable mesh VBO cache minimum lowered from 24 to 12 vertices (set gpu_vbo_min_vertices=24 to compare, restart after editing); detailed section timers disabled. GPU mesh acceleration, HUD reference cache, existing crash guards and resource bounds retained. Original game bots, native 960x544, no AA, no automatic clock changes. No lab autopilot, forced bots, failed navigation-cache restoration or CPU-only mesh trial. No additional navigation throttle, full overlay cache, workload scheduler or memory flush.

LAB05 small-VBO profile achieved 43.963 FPS versus 43.008 and 38.464 FPS in two control phases. Differences in combat workload and VBO hit counts mean the improvement cannot be attributed confidently to the threshold alone. Test on physical hardware, compare matching arena, bot count, clocks and route; record visual issues, FPS/frametime and send nerf-B30.log. No stable 30 FPS or measured B30 gain claim. No public release.
