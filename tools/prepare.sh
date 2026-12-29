#!/usr/bin/env bash
# B01 integration probe; preserves upstream credits and sources.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="$ROOT/work"
mkdir -p "$WORK"
checkout() {
  local url="$1" ref="$2" dir="$3"
  if [ ! -d "$dir/.git" ]; then
    git init "$dir"
    git -C "$dir" remote add origin "$url"
  fi
  git -C "$dir" fetch --depth=1 origin "$ref"
  git -C "$dir" checkout --detach FETCH_HEAD
  test "$(git -C "$dir" rev-parse HEAD)" = "$ref"
}
checkout https://github.com/kroplabeskidu/flipendo.git 3c73840f2ef80a65c541e94c69f7b86c1b652447 "$WORK/flipendo"
cd "$WORK/flipendo"
git submodule update --init --recursive
test "$(git -C src/engine rev-parse HEAD)" = e679ce6f9f914eef3209b484971aa56bceb4d54b
checkout https://github.com/31zzard/flipendo-vita.git 413f1faa4cdf45f2e8481398abcd1f7e2455f619 "$WORK/flipendo/vita"
git -C src/engine reset --hard HEAD
git -C src/engine clean -fd
git -C vita reset --hard HEAD
git -C vita clean -fd
bash tools/apply_patches.sh
cd vita
bash apply_fixes.sh "$WORK/flipendo/src/engine" | tee "$ROOT/work/patches.log"
# Only known optional Harry Potter patch misses are tolerated.
python3 - "$ROOT/work/patches.log" <<'PY'
import sys
from pathlib import Path
allowed = {
    "../../knowwonder/Anim/KWSkeletal.cpp",
    "../../knowwonder/KWLevelCheck.cpp",
    "../../hp1/mods/HP1Mods.cpp",
}
for line in Path(sys.argv[1]).read_text().splitlines():
    if not line.startswith("[FAIL]"):
        continue
    if line not in {f"[FAIL] {p}: pattern not found, nothing changed" for p in allowed}:
        raise SystemExit("Unexpected patch failure: " + line)
    print("Optional HP-only mismatch:", line)
PY
python3 "$ROOT/tools/adapt.py" "$WORK/flipendo"
python3 "$ROOT/tools/cortex_a9.py" "$WORK/flipendo"
patch --batch --fuzz=0 -p1 -d "$WORK/flipendo" < "$ROOT/tools/worker_pool.patch"
for pass in vm_perf collision_perf render_perf audio_perf frame_perf; do
  python3 "$ROOT/tools/$pass.py" "$WORK/flipendo"
done

patch --batch --fuzz=0 -p1 -d "$WORK/flipendo" < "$ROOT/tools/vita_runtime.patch"
python3 "$ROOT/tools/vita_runtime.py" "$WORK/flipendo"
patch --batch --fuzz=0 -p1 -d "$WORK/flipendo" < "$ROOT/tools/scene_runtime.patch"
python3 "$ROOT/tools/scene_runtime.py" "$WORK/flipendo"
python3 "$ROOT/tools/hotpaths.py" "$WORK/flipendo"
python3 "$ROOT/tools/b43.py" "$WORK/flipendo"
python3 "$ROOT/tools/b44.py" "$WORK/flipendo"
python3 "$ROOT/tools/b45.py" "$WORK/flipendo"
python3 "$ROOT/tools/b46.py" "$WORK/flipendo"
python3 "$ROOT/tools/b47.py" "$WORK/flipendo"
python3 "$ROOT/tools/b48.py" "$WORK/flipendo"
python3 "$ROOT/tools/b49.py" "$WORK/flipendo"
python3 "$ROOT/tools/b50.py" "$WORK/flipendo"
python3 "$ROOT/tools/b51.py" "$WORK/flipendo"
python3 "$ROOT/tools/b52.py" "$WORK/flipendo"
python3 "$ROOT/tools/b53.py" "$WORK/flipendo"
python3 "$ROOT/tools/b54.py" "$WORK/flipendo"
python3 "$ROOT/tools/b55.py" "$WORK/flipendo"
python3 "$ROOT/tools/b56.py" "$WORK/flipendo"
python3 "$ROOT/tools/b57.py" "$WORK/flipendo"
python3 "$ROOT/tools/b59.py" "$WORK/flipendo"
python3 "$ROOT/tools/b61.py" "$WORK/flipendo"
python3 "$ROOT/tools/b62.py" "$WORK/flipendo"
python3 "$ROOT/tools/b64.py" "$WORK/flipendo"
python3 "$ROOT/tools/b65.py" "$WORK/flipendo"
python3 "$ROOT/tools/b66.py" "$WORK/flipendo"
python3 "$ROOT/tools/b68.py" "$WORK/flipendo"
python3 "$ROOT/tools/b69.py" "$WORK/flipendo"
python3 "$ROOT/tools/b70.py" "$WORK/flipendo"
python3 "$ROOT/tools/b71.py" --prepared
python3 "$ROOT/tools/cpu73.py" --prepared
python3 "$ROOT/tools/ramp74.py" --prepared
python3 "$ROOT/tools/b75.py" --install
bash "$WORK/flipendo/vita/apply_fixes.sh" "$WORK/flipendo/src/engine" --nerf75

# Replace upstream branding with the user-provided Nerf artwork.
python3 "$ROOT/tools/make_nerf_livearea.py" "$ROOT/assets/livearea" "$WORK/flipendo/vita/sce_sys"
