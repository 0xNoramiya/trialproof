#!/bin/sh
# Run on a CUDA GPU host to serve the pinned verifier with the same llama.cpp build (b13171),
# the same GGUF (SHA-256 checked) and the same generation settings as trialproof/models.py.
# Only the hardware differs from the local CPU server: -ngl offloads all layers to the GPU.
# Usage: TP_KEY=<api key> sh serve.sh   (listens on 0.0.0.0:18789; reach it via an HTTPS proxy)
set -eu
cd "${TP_DIR:-/opt/tp}"
B=b13171
REL=https://github.com/ggml-org/llama.cpp/releases/download/$B
MODEL=Qwen3-1.7B-Q4_K_M.gguf
SHA=b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897
ALIAS=Qwen3-1.7B-b139949c5bd7
for f in llama-$B-bin-ubuntu-cuda-12.8-x64.tar.gz cudart-llama-$B-bin-ubuntu-cuda-12.8-x64.tar.gz; do
  test -f "$f" || curl -sSLO "$REL/$f"
  tar -xzf "$f"
done
test -f $MODEL || curl -sSL -o $MODEL \
  "https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/d7f544eead698dbd1f15126ef60b45a1e1933222/$MODEL"
echo "$SHA  $MODEL" | sha256sum -c -
BIN=$(dirname "$(find . -name llama-server -type f | head -n1)")
export LD_LIBRARY_PATH="$PWD/$BIN:$PWD:${LD_LIBRARY_PATH:-}"
exec "$BIN/llama-server" -m $MODEL --host 0.0.0.0 --port 18789 -a $ALIAS \
  -np 1 -c 16384 -ngl 99 --reasoning off \
  --chat-template-kwargs '{"enable_thinking":false}' \
  --cache-ram 0 --no-webui --no-context-shift --api-key "$TP_KEY"
