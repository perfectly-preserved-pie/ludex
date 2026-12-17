#!/bin/bash
set -eu
cd .xenosaga
export SDL_VIDEO_DRIVER=offscreen
for door in 1 2; do
  ./zohar --hidden --step --game x3 --pack x3d1/converted/main.zpk --data-dir play \
    --game-arg scene=2430,1 --debug-action "@ready x3.story value=150" \
    --debug-action "@ready x3.travel place=2410 entry=$door" --frames 400 --report forest$door.json \
    --capture "forest$door-%d.png" --capture-every 120 >forest$door.log 2>&1
done
