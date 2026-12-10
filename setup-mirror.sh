#!/usr/bin/env bash
set -euo pipefail

mkdir -p mirror-assets
curl -fLSs --retry 2 --connect-timeout 15 --max-time 120 \
  'https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-0.10.21.tgz' \
  -o mirror-assets/tasks-vision.tgz
curl -fLSs --retry 2 --connect-timeout 15 --max-time 120 \
  'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task' \
  -o mirror-assets/hand_landmarker.task.part

if command -v sha256sum >/dev/null 2>&1; then
  verify=(sha256sum --check)
else
  verify=(shasum -a 256 --check)
fi
"${verify[@]}" <<'CHECKSUM'
343736570f433c0100ffc360dbe70f09cc502a5fc573f5cd95954692edc9cfde  mirror-assets/tasks-vision.tgz
fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1  mirror-assets/hand_landmarker.task.part
CHECKSUM

tar -xzf mirror-assets/tasks-vision.tgz -C mirror-assets --strip-components=1 \
  package/vision_bundle.mjs package/wasm
mv mirror-assets/hand_landmarker.task.part mirror-assets/hand_landmarker.task
