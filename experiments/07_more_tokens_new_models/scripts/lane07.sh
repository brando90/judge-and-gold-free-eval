#!/bin/bash
# Experiment 07: run exp 06's generate_06.py for one model on MATH-500 with a 2048-token budget; outputs to ~/jfe07/gen (never ~/jfe06/gen).
# Usage: bash lane07.sh "<gpus, comma list>" <tp> <util> <hf id>
export HF_HUB_OFFLINE=1
export TMPDIR=/lfs/skampere1/0/brando9/tmp06 TRITON_CACHE_DIR=/lfs/skampere1/0/brando9/tmp06/triton TORCHINDUCTOR_CACHE_DIR=/lfs/skampere1/0/brando9/tmp06/inductor
mkdir -p $TMPDIR $TRITON_CACHE_DIR $TORCHINDUCTOR_CACHE_DIR ~/jfe07/gen
cd ~/jfe06
gpus=$1; tp=$2; util=$3; hf=$4
snapdir=$(ls -d ~/.cache/huggingface/hub/models--${hf/\//--}/snapshots/*/ | head -1)
CUDA_VISIBLE_DEVICES=$gpus python3 generate_06.py --model "$snapdir" --name "$hf" --bench math500 --tasks bon_math_tasks.jsonl --mode nonthink \
  --n 16 --limit 0 --max-tokens 2048 --max-model-len 4096 --util $util --tp $tp --out ~/jfe07/gen >> ~/jfe07/log_${hf/\//_}.txt 2>&1
echo "[lane07 done rc=$?] $hf" >> ~/jfe07/lanes.log
