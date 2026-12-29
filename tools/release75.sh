#!/usr/bin/env bash
# Run on a Linux host with Docker after prepare.sh and test_host.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
grep -Fxq 'steady_lights75=1' work/flipendo/vita/render.cfg
docker run --rm --user 0:0 -v "$PWD:/workspace" -w /workspace -i vitasdk/vitasdk:2026.08 bash -seuo pipefail <<'BUILD'
export VITASDK=/usr/local/vitasdk
export PATH="$VITASDK/bin:$PATH"
vdpm install vitaGL vitaShaRK openal-soft libopenmpt libvorbis sdl2_vitagl
rev=ee075319f1a3220db2fd12f67ff69591e7db2ccc
git init /tmp/nerf-vitagl
git -C /tmp/nerf-vitagl fetch --depth=1 https://github.com/Rinnegatamante/vitaGL.git "$rev"
git -C /tmp/nerf-vitagl checkout --detach FETCH_HEAD
test "$(git -C /tmp/nerf-vitagl rev-parse HEAD)" = "$rev"
make -C /tmp/nerf-vitagl -j2 NO_DEBUG=1 HAVE_SHADER_CACHE=1 HAVE_VERTEX_LAYOUT_CACHE=1 HAVE_WVP_ON_GPU=1 install
cd work/flipendo/vita
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DVITA_LTO=ON -DVITA_AGGRESSIVE=ON \
    -DVITA_GAME_DEBUG=OFF -DVITA_NO_SAFE_STATICS=OFF -DVITA_EXTRA_MEMORY=ON -DVITA_HEAP_MB=256 \
    -DCMAKE_AR="$VITASDK/bin/arm-vita-eabi-gcc-ar" -DCMAKE_RANLIB="$VITASDK/bin/arm-vita-eabi-gcc-ranlib"
for pad in 40960 57344 24576 32768; do
    cmake -S . -B build -DVITA_TEXT_PAD_BYTES="$pad"
    if cmake --build build -j2 2>&1 | tee "/workspace/work/build-$pad.log"; then
        python3 /workspace/tools/check_vpk.py build/nerfvita.vpk .
        cp build/nerfvita.vpk /workspace/work/NerfArena-Vita-B75.vpk
        cd /workspace/work
        sha256sum NerfArena-Vita-B75.vpk > NerfArena-Vita-B75.vpk.sha256
        exit 0
    fi
    grep -Fq "segment 1 overlaps" "/workspace/work/build-$pad.log" || exit 1
done
exit 1
BUILD
