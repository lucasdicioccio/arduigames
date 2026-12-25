#!/bin/sh
# Photograph the TFT with the laptop webcam: short manual exposure (the backlit
# screen blows out on auto), capture one frame, then restore auto exposure.
# usage: tools/snap.sh [out.jpg] [exposure, default 60]
OUT=${1:-snap.jpg}; EXP=${2:-60}
DIR=$(dirname "$0")
python3 "$DIR/camexp.py" "$EXP" >/dev/null
ffmpeg -loglevel error -y -f v4l2 -video_size 1280x720 -i /dev/video0 -vf "select=gte(n\,10)" -frames:v 1 "$OUT"
python3 "$DIR/camexp.py" auto >/dev/null
echo "$OUT"
