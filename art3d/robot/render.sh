cd /f/mpc-plugin-builder-sdk/plugins/Voxbotz/art3d/robot
"/c/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b -P robot.py -- "$@" > work/log.txt 2>&1
grep -E "Error|DONE|line " work/log.txt | grep -v HIP | head -20
case "$*" in *--tile*) python finish.py --tile;; *) python finish.py;; esac
