#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")/../.."
mkdir -p Evaluation/training-v4

echo "Rozpoczynam krótki trening Qwen LoRA v4 z kontrolą przeuczenia."
.venv-mlx/bin/mlx_lm lora --config Evaluation/training-v4/config-qwen-lora-v4.yaml \
  2>&1 | tee Evaluation/training-v4/qwen-lora-v4-training.log
echo "Qwen LoRA v4 gotowy."
