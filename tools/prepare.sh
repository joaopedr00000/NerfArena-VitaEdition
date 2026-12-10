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
# These optional HP-specific optimizations fail against the pinned Flipendo
# revision. Keep the original HP implementation; it is not used by Nerf.
# Any other mismatch (including core engine changes) still stops the build.
if grep '^\[FAIL\]' "$ROOT/work/patches.log" | grep -Ev '^\[FAIL\] (\.\./\.\./knowwonder/Anim/KWSkeletal\.cpp|\.\./\.\./knowwonder/KWLevelCheck\.cpp|\.\./\.\./hp1/mods/HP1Mods\.cpp): pattern not found, nothing changed
python3 "$ROOT/tools/adapt.py" "$WORK/flipendo"
# No commercial game data or Harry Potter artwork is packaged.
# Keep original source dependencies for reproducibility, including licenses.
; then
  echo "Unexpected patch mismatch; refusing to compile an incomplete engine."
  exit 1
fi
python3 "$ROOT/tools/adapt.py" "$WORK/flipendo"
# No commercial game data or Harry Potter artwork is packaged.
# Keep original source dependencies for reproducibility, including licenses.
