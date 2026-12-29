#!/usr/bin/env bash
# Run after prepare.sh, using the real generated VitaJobs scheduler.
set -euo pipefail
cd "$(dirname "$0")/.."
vita=work/flipendo/vita
flags=(-std=c++17 -O2 -Wall -Wextra -Werror -pthread)
g++ "${flags[@]}" -I"$vita" tools/test75.cpp -o work/test75
work/test75
bash tools/test_clip75.sh
python3 tools/test_fx71.py
engine="$vita/../src/engine/SurrealEngine"
g++ "${flags[@]}" -Wno-sign-compare -I"$engine" tools/test_utf873.cpp "$engine/Utils/UTF8Reader.cpp" -o work/test_utf873
work/test_utf873
g++ "${flags[@]}" tools/test_ramp74.cpp -o work/test_ramp74
work/test_ramp74
python3 tools/multiplayer_discovery.py --self-test
for test in log_cleanup frame_window vm_dispatch collision_perf render_perf audio_perf mesh_stream route_index scene stability hotpath50 arena56 hud57 gameplay59 gameplay pc61 ai62 b65_wire; do
    echo "Checking $test"
    g++ "${flags[@]}" "tools/test_$test.cpp" -o "work/test_$test"
    "work/test_$test"
done
g++ "${flags[@]}" -I"$vita" tools/test_clip_rows.cpp -o work/test_clip_rows
work/test_clip_rows
# Isolate the production light cache from the platform logger and newlib.
sed -e '/^#include "NerfCacheBudget.h"/d' -e '/^#include "NerfSessionLog.h"/d' "$vita/NerfLightCache.h" > work/NerfLightCache.h
g++ "${flags[@]}" -Iwork -I"$vita" tools/test_light_cache.cpp -o work/test_light_cache
work/test_light_cache
widgets=work/flipendo/src/engine/SurrealWidgets
g++ -std=c++20 -O2 -Werror=shift-count-overflow -I"$widgets/include" -I"$widgets/src/core" \
    tools/test_theme.cpp "$widgets"/src/core/theme_stylesheet_{document,tokenizer}.cpp -o work/test_theme
work/test_theme
# Compare the generated BSP kernels on a small, deterministic host model.
engine=work/flipendo/src/engine/SurrealEngine
g++ -std=c++20 -O2 -Itools/host -I"$engine" -I"$vita" tools/test_bsp.cpp \
    "$engine"/Collision/BottomLevel/{TraceAABBModel,TraceRayModel,OverlapAABBModel}.cpp -o work/test_bsp
work/test_bsp
g++ "${flags[@]}" "$vita/NerfRouteSolverTest.cpp" -o work/test_shared_routes
work/test_shared_routes
g++ "${flags[@]}" -pthread -D__vita__ -Itools/host -I"$vita" tools/test_worker_pool.cpp -o work/test_worker_pool
for lanes in 0 1; do
    for coalesce in 0 1; do
        for sleep in 0 1; do
            RCFG_native_lanes=$lanes RCFG_job_coalesce=$coalesce RCFG_job_sleep=$sleep \
                RCFG_job_timing=$((1-sleep)) timeout 30s work/test_worker_pool
        done
    done
done
python3 -m unittest discover -s lab -p 'test_frame_budget.py' -v
