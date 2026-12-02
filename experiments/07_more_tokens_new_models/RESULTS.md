# Experiment 07 RESULTS (2026-12-01)

Harness: vLLM on skampere1 (A100 80GB), `scripts/generate_06.py` unchanged with `--max-tokens 2048 --max-model-len 4096`, exp-03 sampler (temperature 1.0, top_p 0.95, seed 0, boxed-answer prompt, non-thinking), n=16, all 500 MATH-500 problems. Analysis `scripts/analyze_07.py` (exp-06 scoring code, frozen `PREREG.md`, committed before any sampling, commit 6da0c42). Models: Qwen3.6-27B, Qwen3.5-9B, Qwen3-Coder-30B-A3B-Instruct. No API or plan model was used.

## Takeaway
**The truncation at 1024 tokens was hiding most of these models' accuracy, and the ranking verdict stays YES.** Doubling the budget to 2048 cut truncation from 0.29-0.45 to 0.10-0.20 and raised pass@1_fr by 0.14-0.25; SC_fr rose by almost the same amount for each model. With the three at 2048 (ten others unchanged at 1024), the 13-model MATH-500 SC_fr vs pass@1_fr rule gives tau 0.974, 1 of 78 pairs discordant (gap 0.004), bootstrap P 1.00: YES (exp 06 with all at 1024: tau 0.897, 4 discordant, YES).

## Numbers
- Qwen3.6-27B: truncated 0.433 -> 0.157; pass@1_fr 0.599 -> 0.845; SC_fr 0.571 -> 0.819.
- Qwen3.5-9B: truncated 0.452 -> 0.195; pass@1_fr 0.578 -> 0.810; SC_fr 0.540 -> 0.773.
- Qwen3-Coder-30B-A3B: truncated 0.293 -> 0.101; pass@1_fr 0.706 -> 0.845; SC_fr 0.690 -> 0.832.
- 13 models, (A) all at 1024: tau 0.897, D 4/78, max discordant gap 0.018, boot P 1.00, YES; close pairs 11, concordant 7 (reproduces exp 06).
- 13 models, (B) three at 2048: tau 0.974, D 1/78, max discordant gap 0.004, boot P 1.00, YES; close pairs 7, concordant 6.
- Sensitivity (see Deviations 2): using the last instead of the first copy of the duplicated Coder problems: tau 0.949, D 2/78, gap 0.004, YES; close pairs 7, concordant 5.

## Predictions (PREREG) against outcome
- P1 (truncation below 0.20 for all three): held (0.157, 0.195, 0.101; the 9B is just under).
- P2 (pass@1_fr up by at least 0.03 for 27B and 9B; Coder moves by less than 0.03): the first part held (+0.246, +0.232); the Coder part is **falsified** (+0.139).
- P3 (verdict stays YES): held.

## Caveats
- The 13-model row mixes budgets. The ten other models stayed at 1024; several are truncated a lot there too (Qwen3.5-4B 0.452, Qwen3-1.7B 0.258, Qwen3-8B 0.252, Qwen3-4B 0.241), so their pass@1_fr are 1024-token numbers. This run does not give a fair-budget 13-model verdict.
- Part of the tau gain is geometric, not only less truncation: the three models moved from the dense middle (0.58-0.71) to 0.81-0.85, above the other ten (best 0.724), so close pairs fell from 11 to 7. Fewer close pairs means fewer chances to be discordant.
- Qwen3.6-27B and Qwen3-Coder tie at pass@1_fr 0.845 (ties are not discordant under the rule).
- One seed, one sampler; MATH-500 only.

## Deviations (from PREREG.md; frozen rules unchanged)
1. Qwen3-Coder-30B-A3B needed three launches: attempt 1 (GPUs 4,5) died at engine start, attempt 2 (GPUs 4,7) hung after an NCCL out-of-memory because neighbouring jobs grew on those GPUs, attempt 3 (GPUs 3,5, memory fraction 0.45) ran. PREREG allowed one retry on other GPUs; the extra attempt was the same run on free GPUs, no sample file was analyzed before all three finished.
2. The Coder file ended with 600 lines for 500 problems: the original job's Coder step resumed on the same file while attempt 3 was still writing, so 100 problems were sampled twice (the two copies differ in text, same sampler and seed). Primary analysis keeps the first copy per problem; the last-copy variant is in `results/sensitivity_last_duplicate/` (verdict unchanged, YES).
3. Analysis used the exp-06 n=16 files for the 1024 comparison (skampere1 `~/jfe06/gen/`) and the new files in `~/jfe07/gen/` (not in the repo, 18-24 MB each).

## Reproduce
`python3 scripts/analyze_07.py --gen1024 <dir with exp-06 math500__<hf>.jsonl> --gen2048 <dir with the exp-07 files> --out results` (the Coder 2048 file de-duplicated by first occurrence).

## Next step (within 3 days)
Rerun the ten other models on MATH-500 at 2048 tokens (starting with Qwen3.5-4B, Qwen3-1.7B, Qwen3-8B, Qwen3-4B, the most truncated) so the 13-model verdict is at one budget.
