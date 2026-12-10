#!/usr/bin/env bash
set -euo pipefail

python -m pip install -r requirements-recognition.txt gunicorn==27.0.1
mkdir -p models
curl -fL --retry 3 --connect-timeout 15 --max-time 120 \
  'https://rndml-team-cv.obs.ru-moscow-1.hc.sbercloud.ru/datasets/bukva/models/MobileNetV2_TSM.onnx' \
  -o models/MobileNetV2_TSM.onnx.part
sha256sum --check <<'CHECKSUM'
c8bff60a5da17f63d45a4d0fa348b402938d2fb5db8c672cf8b7ca04ec0c3dba  models/MobileNetV2_TSM.onnx.part
CHECKSUM
mv models/MobileNetV2_TSM.onnx.part models/MobileNetV2_TSM.onnx
bash setup-mirror.sh
