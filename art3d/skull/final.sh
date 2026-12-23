#!/bin/sh
# final.sh: both states at 3x, 420 samples (about 5 minutes on an RTX 3060 Ti), then stock.png and bent.png
B="C:/Program Files/Blender Foundation/Blender 5.1/blender.exe"; D=$(cd "$(dirname "$0")" && pwd -W)
for s in stock bent; do "$B" -b -P "$D/skull.py" -- --state $s; done && "$B" -b -P "$D/finish.py"
echo FINISHED
