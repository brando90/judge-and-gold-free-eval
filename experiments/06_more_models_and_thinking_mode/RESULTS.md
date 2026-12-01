# Experiment 06 RESULTS (2026-12-01)

Harness: vLLM on skampere1 (A100 80GB), exp-03 sampler (temperature 1.0, top_p 0.95, seed 0, boxed-answer prompt), analysis `scripts/analyze_06.py` (frozen `PREREG.md`, committed before any sampling). Models are the ones named in each table; no API or plan model was used.

## Takeaway
**YES.** Format-robust SC (with the fallback extractor) still ranks the 13 models like format-robust pass@1 on a second benchmark (GSM8K), with three more models placed in pass@1 gaps, and the thinking-mode Qwen3 run keeps the ranking. Primary rule (GSM8K, 13 models): tau = 0.923, 3 of 78 pairs discordant, every discordant gap <= 0.002, bootstrap P(tau >= 0.733) = 1.00 -> YES.

## Numbers
- GSM8K, 13 models (n=16, 1319 problems, Qwen3.6-27B top at pass@1_fr 0.960): tau 0.923, D 3/78, max discordant gap 0.002, boot P 1.00, YES. Official GSM8K grader as a secondary: tau 0.872, D 5/78, max gap 0.024, YES. S1 tau 0.949 and S2 tau 0.974: YES.
- MATH-500, 13 models (secondary, own verdict): tau 0.897, D 4/78, max discordant gap 0.018, boot P 1.00, YES.
- Close pairs (pass@1_fr gap < 0.05): GSM8K 12 before (10 models), 27 after (13 models), concordant 10 and 24. MATH-500: 4 before, 11 after, concordant 3 and 7 (the four discordant MATH pairs are the Qwen2.5-7B / Qwen3-4B / Qwen3-8B / Qwen3-Coder group, gaps <= 0.018).
- Thinking mode (Qwen3-4B and Qwen3-8B, n=8, subset; M=15): GSM8K first 300 tau 0.905, D 5/105, gap <= 0.007, YES. MATH-500 first 200 tau 0.943, D 3/105, gap <= 0.003, YES. Both thinking models rank above their non-thinking siblings on both SC_fr and pass@1_fr, same order on both scores (MATH-500: 4B think 0.851 p@1 / 0.822 SC vs 0.726 / 0.692 non-thinking).
- Part A (the ten exp-05 models on GSM8K, rule and seed of exp 05): primary tau 0.911, D 2/45, gap <= 0.002, YES; secondary tau 0.867, YES. These come from my own re-sample, see Deviations.

## The three new models (frozen rule, pilot MATH-500 n=2)
Qwen3.6-27B (pilot 0.594, 2 close pairs), Qwen3.5-9B (0.584, 1 close pair) are in the 0.55-0.70 range. Qwen3-Coder-30B-A3B-Instruct (0.706, 3 close pairs) is a fill outside the range (only two candidates fell inside), as PREREG says. At n=16 their MATH-500 pass@1_fr is 0.599, 0.578, 0.706; on GSM8K 0.960, 0.935, 0.946 (the top of the GSM8K ranking, where gaps are small).

## Caveats
- Truncation at 1024 tokens is large for the new Qwen3.x non-thinking models on MATH-500 (Qwen3.6-27B 0.43, Qwen3.5-9B 0.45, Coder 0.29): the fallback extractor carries their scores. That is the setting being tested, not a defect, but absolute MATH-500 pass@1 for them is a 1024-token number.
- Thinking runs are subsets with n=8 (200 MATH-500 and 300 GSM8K problems); truncation at 8192 tokens 0.14-0.17 on MATH-500, 0.01 on GSM8K.
- Math-Verify printed "Timeout during comparison" at least once in the 10-minute analysis; timed-out comparisons count as no match (not counted).
- Only one seed and one sampler; discordant pairs sit at gaps <= 0.018 (MATH-500) and <= 0.002 (GSM8K), so the verdict says nothing about pairs separated by more.

## Deviations (from PREREG.md; frozen rules unchanged)
1. Part A was meant to re-score exp 05's own samples. Grok never delivered them from mercury2, so I re-sampled the ten models on GSM8K here (same prompt, sampler, frozen task file, 1319 x n=16). Exp 05's own samples were not used; its lab-log line quoted tau 0.956 (1 discordant) and 0.911, which match my S1 and primary numbers but were not compared row by row.
2. Meta-Llama-3.1-8B-Instruct: the cached snapshot held only config.json; I downloaded meta-llama/Llama-3.1-8B-Instruct and sampled from it.
3. A launch error (wrong folder, pilot files reused) was found and fixed before any n=16 file was analyzed; pilot files are kept in `results/pilot` and were not used for SC.

## Reproduce
`python3 scripts/analyze_06.py run --gen06 <dir> --gsm05-gen <dir with bon_gsm8k__*.jsonl> --gsm-tasks <tasks_gsm8k_test.jsonl> --out results`. Sample files are on skampere1 `~/jfe06/gen/` (not in the repo, 13-32 MB each).

## Next step (within 3 days)
Re-score exp 05's own mercury2 samples when Grok delivers them to confirm Part A row by row; then a longer max_tokens (2048) rerun of the three new models on MATH-500 to separate truncation from ranking.
