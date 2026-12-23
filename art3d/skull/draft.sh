#!/bin/sh
# draft.sh [states]: quick look
B="C:/Program Files/Blender Foundation/Blender 5.1/blender.exe"; D=$(cd "$(dirname "$0")" && pwd -W)
for s in ${@:-stock bent}; do "$B" -b -P "$D/skull.py" -- --state $s --draft 2>&1 | grep -E "Error|Traceback|line|Saved|Time:" | grep -v "Sample" | tail -8; done
"$B" -b -P "$D/finish.py" -- --draft 2>&1 | grep -E "Error|Traceback|line"
