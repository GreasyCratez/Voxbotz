#!/usr/bin/env bash
# Voxbotz: the extra checks that need Linux (or WSL), on top of python tools/build_all.py.
#
#   tools/check_linux.sh        engine probe under ASan/UBSan, arm32 libc-import check, native .so
#                               (and the end-to-end test of the real library, when tests/plugin_e2e.cpp exists)
#
# Run tools/build_all.py first (it makes the arm32 build this inspects). Needs g++, readelf and python3; zig from the
# SDK, from $ZIG, or ~/mftools/zigpkg/ziglang/zig. The SDK is two folders up (<sdk>/plugins/Voxbotz) or $MPC_SDK.
set -euo pipefail
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
SDK="${MPC_SDK:-$(cd "$PROJ/../.." && pwd)}"
SLUG=voxbotz
cd "$PROJ"
ZIG="${ZIG:-$(command -v zig || echo "$HOME/mftools/zigpkg/ziglang/zig")}"
[ -n "${PYLIB:-}" ] && export PYTHONPATH="$PYLIB${PYTHONPATH:+:$PYTHONPATH}"
[ -d "$HOME/mftools/pylib" ] && export PYTHONPATH="$HOME/mftools/pylib${PYTHONPATH:+:$PYTHONPATH}"
ZIGARG=(); [ -x "$ZIG" ] && ZIGARG=(--zig "$ZIG")
[ -f "$SDK/tools/build.py" ] || { echo "No MPC Plugin SDK at $SDK (set MPC_SDK)"; exit 1; }

echo "== engine probe (tests/probe.cpp, ASan/UBSan) and the two native libraries, side by side"
mkdir -p build/linux build/demo
(g++ -std=c++17 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined -fno-omit-frame-pointer -Wall -Wextra \
    -I"$SDK/framework" -Isrc tests/probe.cpp -o build/linux/probe_asan 2>build/linux/probe_build.log
 export UBSAN_OPTIONS=print_stacktrace=1
 pids=()
 for part in core live bends "stress 44100" "stress 96000" "programs 0 4" "programs 1 4" "programs 2 4" "programs 3 4"; do
   ./build/linux/probe_asan $part > "build/linux/asan_${part// /_}.log" 2>&1 & pids+=($!)
 done
 for p in "${pids[@]}"; do wait "$p"; done) & PROBE=$!
(cd "$SDK" && python3 tools/build.py "$PROJ" --target native "${ZIGARG[@]}" >"$PROJ/build/linux/native.log" 2>&1 &&
 python3 tools/build.py "$PROJ/Voxbotz Send" --target native "${ZIGARG[@]}" >"$PROJ/build/linux/native-mic.log" 2>&1) & LIBS=$!
wait $LIBS || { tail -20 build/linux/native*.log; exit 1; }
wait $PROBE || { tail -25 build/linux/probe_build.log build/linux/asan_*.log; exit 1; }
echo "ok"

echo "== arm32 imports that pass structs to libc (the DualBank fstat lesson)"
ARM32=$(find build -name "$SLUG-arm32.so" | head -1)
[ -n "$ARM32" ] || { echo "no arm32 build: run python tools/build_all.py first"; exit 1; }
if readelf --dyn-syms "$ARM32" | grep -E ' (fstat|stat|lstat|__fxstat|__xstat)' ; then
  echo "WARNING: struct-passing libc call in arm32 build"; else echo "none"; fi

echo "== end-to-end: both real libraries in one process, joined by /dev/shm"
g++ -std=c++17 -O2 -Wall -I"$SDK/framework" -Isrc tests/plugin_e2e.cpp -ldl -o build/linux/plugin_e2e
./build/linux/plugin_e2e "$PROJ/build/native/$SLUG.so" "$PROJ/Voxbotz Send/build/native/voxbotz-send.so"
echo "== all Linux checks passed"
