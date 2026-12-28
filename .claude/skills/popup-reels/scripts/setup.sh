#!/usr/bin/env bash
# Installs everything the popup-reels skill needs. Safe to re-run; takes about a minute the first time.
set -euo pipefail
CACHE="${POPUP_REELS_CACHE:-$HOME/.cache/popup-reels}"
mkdir -p "$CACHE/models"
command -v ffmpeg >/dev/null || { echo "ffmpeg is missing. Mac: brew install ffmpeg. Linux: apt-get install ffmpeg"; exit 1; }
python3 -c "import faster_whisper, onnxruntime, ai_edge_litert, PIL, numpy" 2>/dev/null || {
  python3 -m venv "$CACHE/venv"
  "$CACHE/venv/bin/pip" install -q faster-whisper onnxruntime ai-edge-litert pillow numpy
}
cd "$CACHE"
[ -f package.json ] || npm init -y >/dev/null
[ -d node_modules/lucide-static ] && [ -d node_modules/simple-icons ] || npm i --silent lucide-static simple-icons
node -e "require('playwright')" 2>/dev/null || { npm i --silent playwright && npx playwright install chromium; }
# MODNet (Apache-2.0): cuts the speaker out so titles can sit behind them.
[ -s models/modnet.onnx ] || { curl -fsSL -o models/modnet.tmp https://huggingface.co/Xenova/modnet/resolve/main/onnx/model.onnx && mv models/modnet.tmp models/modnet.onnx; }
# Google selfie segmenter (Apache-2.0): tells the speaker apart from the background.
[ -s models/selfie.tflite ] || { curl -fsSL -o models/selfie.tmp https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/latest/selfie_multiclass_256x256.tflite && mv models/selfie.tmp models/selfie.tflite; }
echo "popup-reels ready ($CACHE)"
