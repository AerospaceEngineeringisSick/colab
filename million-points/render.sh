#!/bin/bash
# Renders the whole film from nothing. ./render.sh [build dir] [fps]    ONLY="2 5" ./render.sh redoes just those twelfths
# needs: g++, ffmpeg, fluidsynth, musescore-general-soundfont, python3 (numpy scipy pillow soundfile),
#        fonts-ebgaramond fonts-inter fonts-jetbrains-mono fonts-noto-core fonts-noto-cjk
set -euo pipefail
cd "$(dirname "$0")"; B=${1:-build}; FPS=${2:-30}; mkdir -p "$B/seg"; B=$(cd "$B" && pwd); END=$(awk '/T_END/{print int($3)}' src/shots.h); N=$((END*FPS)); K=12
g++ -DALL -DF3 -DF4 -Ofast -march=native -std=c++17 -o "$B/film" src/film.cpp
python3 src/prep.py "$B"; "$B/film" "$B" mask 1 x x; python3 src/canvas.py "$B"
[ -f "$B/score.wav" ] || python3 src/score.py "$B"
[ -n "${ONLY:-}" ] || rm -f "$B"/seg/*; export B FPS N K
seg() { a=$((N*$1/K)); b=$((N*($1+1)/K)); "$B/film" "$B" range 1 "$FPS" $a $b | ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s 1920x1080 -r "$FPS" -i - -vf scale=out_color_matrix=bt709:out_range=tv -c:v libx264 -preset ultrafast -threads 1 -qp 8 -pix_fmt yuv444p "$B/seg/$(printf %02d "$1").mkv"; echo "chunk $1 done"; }
export -f seg; printf '%s\n' ${ONLY:-$(seq 0 $((K-1)))} | xargs -P"$(nproc)" -I{} bash -c 'seg {}'
for f in "$B"/seg/*.mkv; do echo "file '$f'"; done > "$B/list.txt"
# The grey picture has to be grey in the file, not just in the renderer: fresh keyframe at the cut, chroma pinned to neutral until the collapse.
GREY=$(awk '/T_GREY/{print $3}' src/shots.h); COL=$(awk '/T_COLLAPSE/{print $3}' src/shots.h)
enc() { ffmpeg -v error -y -f concat -safe 0 -i "$B/list.txt" "$@"; }
V=(-vf "hue=s=0:enable='between(t,$GREY-0.001,$COL-0.001)',format=yuv420p" -force_key_frames "$GREY,$COL" -c:v libx264 -preset slow -b:v "${RATE:-2600k}" -maxrate 9M -bufsize 18M -aq-mode 3 -passlogfile "$B/pass" -color_primaries bt709 -color_trc bt709 -colorspace bt709)
enc -map 0:v "${V[@]}" -pass 1 -an -f null -
enc -i "$B/score.wav" -map 0:v -map 1:a "${V[@]}" -pass 2 -c:a aac -b:a 224k -movflags +faststart -t $END "$B/film.mp4"
ls -la "$B/film.mp4"
