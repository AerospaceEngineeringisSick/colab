#!/usr/bin/env bash
# ./render.sh MODE [scene ...]     MODE: stills | draft | final | 4k      (no scene = all of them)
# GPU=HIP by default (AMD). Use GPU=OPTIX, CUDA, ONEAPI, or GPU=CPU. Results land in out/. Safe to stop and re-run.
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-stills}; shift || true
gpu=${GPU:-HIP}; py=${PYTHON_BIN:-.venv/bin/python}
all=(corridor rov blast bauble neon rain_window ocean dunes dew marbles)
scenes=("$@"); [ ${#scenes[@]} -gt 0 ] || scenes=("${all[@]}")
step=1; fps=24
case $mode in
  stills) res=1920x1080 spp=128 ;;
  draft)  res=640x360   spp=24 step=2 fps=12 ;;
  final)  res=1920x1080 spp=192 ;;
  4k)     res=3840x2160 spp=256 ;;
  *) echo "Unknown mode '$mode' (stills | draft | final | 4k)"; exit 1 ;;
esac
res=${RES:-$res}; spp=${SPP:-$spp}
if [ "${STEP:-}" ]; then step=$STEP; fps=$((24 / step)); fi
if [ ! -x "$py" ]; then
  command -v uv >/dev/null || { echo "Install uv first: https://docs.astral.sh/uv/"; exit 1; }
  uv venv -p 3.13 .venv && uv pip install -p .venv/bin/python bpy==5.3.1 numpy scipy scikit-image pillow imageio-ffmpeg
fi
ff=$(command -v ffmpeg || "$py" -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')
dev=(); [ "$gpu" = CPU ] || dev=(--gpu "$gpu")
[ "$mode" != draft ] || export BLAST_RES=${BLAST_RES:-88}
declare -A hero=([corridor]=176 [rov]=172 [blast]=40 [bauble]=90 [neon]=60 [rain_window]=70 [ocean]=60 [dunes]=60 [dew]=60 [marbles]=70)
failed=()
for s in "${scenes[@]}"; do
  [ -f "scenes/$s.py" ] || { echo "No scene called '$s'. Pick from: ${all[*]}"; failed+=("$s"); continue; }
  d=out/$mode/$s; mkdir -p "$d"; range=(--step "$step"); [ "$mode" != stills ] || range=(--start "${hero[$s]}" --end "${hero[$s]}")
  echo "=== $s ($mode, $res, $spp samples, $gpu)"
  if "$py" -W ignore "scenes/$s.py" --out "$d/exr" --res "$res" --spp "$spp" "${range[@]}" "${dev[@]}" > "$d/log.txt" 2>&1 && "$py" -W ignore grade.py "$d/exr" "$d/png" >> "$d/log.txt" 2>&1; then
    if [ "$mode" = stills ]; then cp "$d/png/"*.png "out/$mode/$s.png"; echo "    out/$mode/$s.png"
    else "$ff" -v error -y -framerate "$fps" -pattern_type glob -i "$d/png/*.png" -c:v libx264 -crf 14 -preset slow -pix_fmt yuv420p -movflags +faststart "out/$mode/$s.mp4"; echo "    out/$mode/$s.mp4"; fi
  else failed+=("$s"); echo "    FAILED, last lines of $d/log.txt:"; tail -n 5 "$d/log.txt"; fi
done
[ ${#failed[@]} -eq 0 ] || { echo "Failed: ${failed[*]}"; exit 1; }
