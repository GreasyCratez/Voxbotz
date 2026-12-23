#!/bin/bash
# hear.sh <folder>: ten recognisers side by side, then a score (right word first / among the first four)
D=$(cygpath -w "$1"); for p in 0 1 2 3 4 5 6 7 8 9; do powershell -NoProfile -ExecutionPolicy Bypass -File tests/hear.ps1 "$D" $p 10 > "$1/h$p.txt" 2>&1 & done; wait
cat "$1"/h?.txt | tr -d '\r' | awk -F'\t' 'NF==3{n++; same=($1==$2)||($1=="To"&&$2=="Two")||($1=="Two"&&$2=="To")||($1=="For"&&$2=="Four")||($1=="Four"&&$2=="For")||($1=="Know"&&$2=="No")||($1=="No"&&$2=="Know"); if(same)ok++; else {bad=bad" "$1">"$2; if(index("/"$3"/","/"$1"/"))near++}} END{print "right "ok"/"n", near "near+0; print bad}'
