#!/usr/bin/env bash
# Compare real polygon code against the full six-plane traversal on a host.
set -euo pipefail
cd "$(dirname "$0")/.."
engine=work/flipendo/src/engine/SurrealEngine
vita=work/flipendo/vita
dir=work/clip75
mkdir -p "$dir"
sed '/^#include "VitaMatNeon.h"/c\inline vec4 VitaMulPoint(const mat4\& m,float x,float y,float z){return m*vec4(x,y,z,1.f);}' \
    "$vita/VitaClipperPolygon.h" > "$dir/VitaClipperPolygon.h"
sed -e '1i #include <sstream>' \
    -e '/^int main()/i void LogMessage(const std::string\&){}' \
    -e 's/vec4(0.0f)/vec4(0.f,0.f,0.f,1.f)/g' \
    -e 's/bool va = Triangles(a, pts, n, solid);/bool va = false;/' \
    -e '/bool vb = b.VitaCheckPolygon/a\            std::fputc(vb,stdout);' \
    -e '/for (int y = 0; y < a.ViewportHeight/i\        std::fwrite(b.VitaBits.bits.data(),4,b.VitaBits.bits.size(),stdout);' \
    "$vita/tests/cliptest.cpp" > "$dir/cases.cpp"
g++ -std=c++20 -O2 -D__vita__ -I"$dir" -Itools/host -I"$engine" -I"$vita" \
    "$dir/cases.cpp" "$engine"/{Render/BspClipper,Math/mat,Math/FrustumPlanes}.cpp -o "$dir/test"
for mode in 0 1; do
    RCFG_clip_fast_inside=$mode RCFG_clipper_scale=25 RCFG_clipper_bits=1 "$dir/test" > "$dir/$mode.bin"
done
cmp "$dir/0.bin" "$dir/1.bin"
echo '120000 polygons: visibility and scene coverage matched'
