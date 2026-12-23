#!/bin/bash
# Speaks the word list with Flite (inside ffmpeg) and measures it into src/vb_rom.h. Run from the project folder:
#   bash tools/speech_rom.sh <C++ compiler ...>
set -e
out=build/rom; mkdir -p $out
python -c "
import re; s=open('src/vb_params.h',encoding='utf8').read()
names=re.findall(r'\"([^\"]*)\"', re.search(r'wordNames\[.*?\{(.*?)\};', s, re.S).group(1))[1:]
open('$out/names.txt','w',newline='\n').write('\n'.join(names)+'\n')"
i=0; files=()
while read -r w; do i=$((i+1)); f=$out/$(printf %02d $i).wav; files+=($f)
  v=$(grep -E "^$w " tools/speech_voices.txt 2>/dev/null | cut -d' ' -f2 || true)
  ffmpeg -v error -y -f lavfi -i "flite=text='$w.':voice=${v:-awb}" -ar 44100 -ac 1 $f </dev/null & (( i % 12 )) || wait; done < $out/names.txt; wait
"$@" -std=c++17 -O2 -I../../framework -o build/speech_rom.exe tools/speech_rom.cpp
./build/speech_rom.exe src/vb_rom.h "${files[@]}"
