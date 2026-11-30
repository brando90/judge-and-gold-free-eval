#!/bin/bash
# Experiment 06: run generate_06.py for one model on given GPUs (resumes; done problems are skipped).
# Usage: bash lane.sh "<gpus, comma list>" <tp> <util> <hf id> <bench math500|gsm8k> <mode nonthink|think> <n> <limit|0> <max_tokens> <max_model_len>
# Needs ~/jfe06/{generate_06.py,bon_math_tasks.jsonl,tasks_gsm8k_test.jsonl}; outputs to ~/jfe06/gen; log ~/jfe06/log_<model>_<bench>_<mode>.txt
export HF_HUB_OFFLINE=1
# the host's / is nearly full: keep every cache and temp file on /lfs
export TMPDIR=/lfs/skampere1/0/brando9/tmp06 TRITON_CACHE_DIR=/lfs/skampere1/0/brando9/tmp06/triton TORCHINDUCTOR_CACHE_DIR=/lfs/skampere1/0/brando9/tmp06/inductor
mkdir -p $TMPDIR $TRITON_CACHE_DIR $TORCHINDUCTOR_CACHE_DIR
cd ~/jfe06
gpus=$1; tp=$2; util=$3; hf=$4; bench=$5; mode=$6; n=$7; limit=$8; mt=$9; ml=${10}
snapdir=$(ls -d ~/.cache/huggingface/hub/models--${hf/\//--}/snapshots/*/ | head -1)
tasks=bon_math_tasks.jsonl; [ "$bench" = gsm8k ] && tasks=tasks_gsm8k_test.jsonl
CUDA_VISIBLE_DEVICES=$gpus python3 generate_06.py --model "$snapdir" --name "$hf" --bench $bench --tasks $tasks --mode $mode \
  --n $n --limit $limit --max-tokens $mt --max-model-len $ml --util $util --tp $tp --out gen >> "log_${hf/\//_}_${bench}_${mode}.txt" 2>&1
echo "[lane done rc=$?] $hf $bench $mode" >> ~/jfe06/lanes.log
