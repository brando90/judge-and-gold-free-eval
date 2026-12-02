# PREREG: experiment 07, does a 2048-token budget change the MATH-500 verdict for the three exp-06 models?

Dated 2026-12-01 (Tue). Written and committed BEFORE any experiment-07 sampling. Follows experiment 06 (commit ed40c3a), whose caveat was:
at 1024 max tokens the new Qwen3.x non-thinking models are cut off a lot on MATH-500 (Qwen3.6-27B 0.43, Qwen3.5-9B 0.45, Qwen3-Coder-30B-A3B 0.29),
so their format-robust scores lean on the fallback extractor. Exp 06 numbers read before this file: MATH-500 13-model tau 0.897, D 4/78, YES;
pass@1_fr 0.599 (27B), 0.578 (9B), 0.706 (Coder).

## Question
Separate truncation from ranking: when Qwen3.6-27B, Qwen3.5-9B and Qwen3-Coder-30B-A3B-Instruct get 2048 tokens instead of 1024 on MATH-500,
(a) how much does truncation fall, (b) how much do pass@1_fr and SC_fr move, and (c) does format-robust SC (SC_fr) still rank the 13 models
like format-robust pass@1 (pass@1_fr)?

## Design (everything else frozen from exp 03 / 04 / 06)
- Models: the three above only. Benchmark: MATH-500 (`experiments/tfa-vs-judge/runs/bon_math_tasks.jsonl`, 500 problems), n = 16,
  non-thinking mode, boxed-answer prompt, temperature 1.0, top_p 0.95, seed 0, bf16 vLLM on skampere1, `scripts/generate_06.py` unchanged
  with `--max-tokens 2048 --max-model-len 4096`. New samples go to a new folder; exp-06 files are not touched or reused.
- Extractor, answer key, gold match, SC definition, rule and ties: exactly exp 06 (`analyze_06.py`).
- The other ten models keep their exp 03/04 samples (1024 tokens). So the 13-model row mixes budgets (ten at 1024, three at 2048). This is
  disclosed; it is the intended comparison (the ten were never truncation-limited at that scale in exp 04, their truncation rates are reported).
- Bootstrap: 2000 resamples of problems, one resample shared by all models, seed 20261201, written to `results/bootstrap_seed.json` before any resample.

## Analyses (`scripts/analyze_07.py`)
1. Per model, 1024 vs 2048: truncated share, tier shares, pass@1_fr, SC_fr (same problems, same n).
2. 13-model MATH-500 ranking, SC_fr vs pass@1_fr, exp-04 rule (YES: tau >= 0.80 AND every discordant gap < 0.05 AND bootstrap P(tau >= 0.733) >= 0.80;
   NO: tau < 0.60 OR any discordant gap >= 0.10; INCONCLUSIVE otherwise). Reported for (A) all 13 at 1024 (must reproduce exp 06: tau 0.897) and
   (B) the three at 2048.
3. Close pairs (pass@1_fr gap < 0.05) and how many are concordant, for (A) and (B).

## Predictions (frozen now, written before any sample)
- P1: truncation falls for all three, to below 0.20 each (27B and 9B from about 0.44; Coder from 0.29).
- P2: pass@1_fr rises by at least 0.03 for Qwen3.6-27B and Qwen3.5-9B; Coder moves by less than 0.03.
- P3: the 13-model MATH-500 verdict (B) stays YES (tau >= 0.80, all discordant gaps < 0.05).
  Falsified by: INCONCLUSIVE or NO, or any discordant gap >= 0.05.
- Not a claim: anything about GSM8K, thinking mode, other seeds or other samplers (one seed, one sampler).

## Stopping
If a model's job crashes or its GPU runs out of memory, retry once on other GPUs; a model that still fails is reported as missing, and the verdict is then
over the models that finished (stated in RESULTS.md). No sample file is analyzed before all three finish.
