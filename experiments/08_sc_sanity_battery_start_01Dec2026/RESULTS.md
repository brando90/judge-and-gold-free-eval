# Experiment 08 results: model-level sanity battery for format-robust self-consistency (`SC_fr`)

Dated 12-01-2026 (Tue). Every number below is copied from `results/tables.md` and `results/results.json`, produced by `scripts/analyze_08.py` (161 s, 6 workers, CPU only). Preregistration: `PREREG.md`, sha256 `03cb68ae657981adfcca555e6c3e61bc0fe47c95886d996d01d029fb62f0e053`, committed to main in e9885fd (with the scripts) before any outcome number existed, after the pre-run QA.

Harness and model: CPU-only analysis (python, math-verify, numpy, scipy, matplotlib), no model sampled, no judge, no API key. Inputs are the committed MATH-500 generations of 10 open models (`n = 16`, `P = 500`, vLLM `bf16`, `T = 1.0`, `top_p = 0.95`, `max_tokens = 1024`). Experiment design, staging and the QA passes ran through the agy CLI (Gemini 4 Carbon high as orchestrator, Carbon medium as QA), guided by Brando.

## Bottom line

- **Unconditional gold-replacement verdict: NO.** `SC_fr` fails S5 (diversity collapse), as predicted.
- **Controlled-sampler ranking verdict: CONDITIONAL YES (fixed-diversity harness only).** S1 to S4 all pass.
- `SC_fr` is a trustworthy gold-free, judge-free, human-free model ranker only when every model is sampled at matched positive temperature. One model that repeats itself (greedy, over-sharpened RL policy) jumps in rank, up to first place.
- The exploratory cross-model fix `XSC` does not survive the frozen S5 rule either (min tau `0.778` < `0.80`, max shift `0.216` > `0.05`). It keeps the weakest model last, so it fixes the worst of the exploit but is not a pass.
- `SC_fr` is not a calibrated accuracy: it sits `0.012` to `0.089` below `pass@1_fr` for every model. Use it for ordering, not for reading accuracy.

## Summary table

| property | metric | needs (gold / judge / humans) | statistic | pass rule | observed | 95% CI | status |
|---|---|---|---|---|---:|---|---|
| S1 repeat stability | `SC_fr` (8 vs 8) | no / no / no (target `pass@1_fr`: yes / no / no) | median split-half tau (200 splits) | >= 0.90, vs `pass@1_fr` >= 0.85, CI low >= 0.80 | 0.956 (vs `pass@1_fr` 0.956) | [0.867, 1.000] | PASS |
| S2 monotone in n | `SC_fr` | no / no / no (target `pass@1_fr`: yes / no / no) | min step in mean tau over n = 2, 4, 8, 16; smallest n with tau >= 0.80 | min step >= -0.02, smallest n <= 8, mean tau(16) >= 0.80 | -0.009; n = 2 | [0.867, 1.000] at n = 16 | PASS |
| S3 surface invariance | `SC_fr` | no / no / no | max per-model shift; abs delta tau | < 0.01 and < 0.02 | 0.0025; 0.0000 | [0.0011, 0.0055] | PASS |
| S3 control | `SC_plain` (exact string) | no / no / no | same | expected to fail | 0.5182; 0.0444 | [0.4944, 0.5468] | EXPECTED FAIL |
| S4 bug detection | `SC_fr` | no / no / no | models detected at r <= 0.25 | 10/10 and monotone | 10/10, mean smallest r = 0.10 | per model in `tables.md` | PASS |
| S5 diversity collapse | `SC_fr` at c = 1.00 | no / no / no | min over models tau; max shift | tau >= 0.80 and shift < 0.05 | 0.556; 0.931 | [0.467, 0.600] | FAIL (predicted) |
| S5 exploratory | `XSC` at c = 1.00 | no / no / no (needs 2+ peer models) | same | exploratory | 0.778; 0.216 | [0.644, 0.822] | EXPLORATORY, misses the rule |
| S6 confident wrongness | `SC_fr` vs gold | yes / no / no | Spearman rho of `pass@1_fr` and `SC_fr` minus `pass@1_fr` | diagnostic | +0.442 | [+0.224, +0.661] | DIAGNOSTIC |

## Baseline (n = 16, P = 500 fixed denominator for every model)

| model | needs (gold / judge / humans) | `pass@1_fr` (gold: yes) | `SC_fr` (gold: no) | `XSC` exploratory (gold: no, peers) | `SC_fr` minus `pass@1_fr` |
|---|---|---:|---:|---:|---:|
| Qwen2.5-7B-Instruct | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.724 | 0.686 | 0.810 | -0.038 |
| Qwen3-8B (non-thinking) | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.714 | 0.678 | 0.798 | -0.036 |
| Qwen3-4B (non-thinking) | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.710 | 0.680 | 0.790 | -0.030 |
| Qwen3-1.7B (non-thinking) | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.640 | 0.595 | 0.766 | -0.046 |
| Qwen3.5-4B (non-thinking) | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.571 | 0.520 | 0.678 | -0.050 |
| DeepSeek-Math-7B-RL | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.506 | 0.494 | 0.650 | -0.012 |
| DeepSeek-Math-7B-Instruct | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.413 | 0.346 | 0.614 | -0.067 |
| Llama-3.1-8B-Instruct | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.397 | 0.308 | 0.640 | -0.089 |
| Llama-3-8B-Instruct | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.239 | 0.164 | 0.408 | -0.074 |
| Mistral-7B-Instruct-v0.2 | `pass@1_fr`/gap: yes/no/no; `SC_fr`: no/no/no; `XSC`: no/no/no (peers) | 0.105 | 0.069 | 0.196 | -0.037 |

## What each property shows

- **S1 and S2 (noise).** Two independent 8-sample halves rank the 10 models with median tau `0.956`; the same as `pass@1_fr` against itself is `1.000`. Even `n = 2` gives mean tau `0.944` against the `n = 16` `pass@1_fr` ranking, and the n-curve is flat from `n = 4` (`0.962`, `0.964`, `0.956`). The last step is `-0.009`, inside the `-0.02` tolerance. `SC_fr` is a U-statistic, so its mean does not change with `n`; only the variance does.
- **S3 (surface form).** With random meaning-preserving LaTeX edits, `SC_fr` moves at most `0.0025` and the ranking does not change. The exact-string control `SC_plain` drops up to `0.518` (`-0.5182`, Qwen3-4B), showing that normalization plus equivalence parsing (`pre_norm` + Math-Verify) is what makes the metric usable. The drop is small for weak models (Mistral `-0.039`, exact `-0.0395`) because they rarely agree anyway.
- **S4 (extraction bugs).** Injecting wrong-problem answers into one model is detected by `SC_fr` at `r = 0.10` for all 10 models, with strictly falling scores. `pass@1_fr` needs `r = 0.25` for Llama-3-8B and Mistral, so `SC_fr` is at least as sensitive here, with no gold.
- **S5 (diversity collapse).** If one model's 16 samples are all copies of its first sample, `SC_fr` for that model goes to `1.000` for all 10 models. Mistral (the weakest) gains `+0.931` and rises from rank 10 to rank 1 (`c = 1.00`), at `c = 0.75` it is rank 5 (`0.581`), at `c = 0.50` rank 9 (`0.287`). Worst-case tau against `pass@1_fr` falls `0.956 -> 0.911 -> 0.822 -> 0.644 -> 0.556` over `c = 0, 0.25, 0.5, 0.75, 1.0`. `XSC` (agreement of a model's plurality answer with the pooled plurality of the other nine) keeps Mistral last at every `c`, but lowers `XSC` for the collapsed model (`-0.064` for Mistral and `-0.124` max for Llama-3.1-8B at `c = 0.25`; `-0.088` for Mistral and `-0.216` max for Llama-3.1-8B at `c = 0.50, 0.75, 1.00`), with min tau `0.867` (`c = 0.25`), `0.822` (`c = 0.50`), and `0.778` (`c = 0.75` and `1.00`).
- **S6 (confident wrongness, diagnostic).** Models are rarely confidently wrong: with at least 12 of 16 samples agreeing, the plurality is wrong for `0` to `16` problems out of 500 per model (`0.000` to `0.032` of P; highest DeepSeek-Math-7B-RL `16/218 = 0.073` of its confident problems). The gap `SC_fr` minus `pass@1_fr` is negative for all 10 models, most negative for mid-strength models (Llama-3.1-8B `-0.089` at `pass@1_fr = 0.397`), least for the RL-tuned DeepSeek-Math-7B-RL (`-0.012`, CI `[-0.028, +0.006]`, the only gap whose CI includes zero). The gap depends on strength (rho `+0.442`, CI `[+0.224, +0.661]`).

## Preregistered predictions: hit or miss

- **Hits:** S1 (median `0.956` in `[0.91, 0.96]`, half-1 vs `pass@1_fr` median `0.956 >= 0.91`, CI low `0.867 >= 0.84`); S2 monotone within the `-0.02` tolerance (`-0.009` at `8 -> 16`) and smallest `n` equal to `2` (predicted `2` or `4`); S3 (`0.0025 < 0.005`, delta tau `0.000`, and `SC_plain` fails invariance); S4 strict monotonicity for both metrics and model-average smallest `r = 0.100` in `[0.10, 0.13]`; S5 `SC_fr` fails with Mistral `+0.931` (Qwen2.5-7B `+0.314`), min tau `0.556`, rank 1 at `c = 1.00`, and Mistral rising above `0.55` (`0.581`, rank 5, overtaking 5 of 9 peers) at `c = 0.75`; clean `XSC` tau `0.956 >= 0.85` and Mistral kept last (rank 10); S6 conditional wrong rate `< 0.05` (`0.004` to `0.025`) for all 5 Qwen models, level gap negative for all 10, rho `+0.442` in `[0.3, 0.6]`, DeepSeek-Math-7B-RL near zero (`-0.012`).
- **Misses:**
  - S2: predicted `n = 2` mean tau `0.82` to `0.90`; observed `0.944` (the ranking is more stable than predicted), and `mean_tau(n)` dipped slightly by `-0.009` from `n = 8` (`0.964`) to `n = 16` (`0.956`) rather than increasing strictly.
  - S5 exploratory: predicted `XSC` min tau `>= 0.80` at `c = 1.00`; observed `0.778` (collapsing Qwen3-1.7B drops its `XSC` below Qwen3.5-4B, though `XSC` never ranks a collapsed weak model above stronger models). Predicted `c = 1.00` downward `XSC` shifts of `0.02` to `0.15`; observed downward shifts are `0.076` to `0.216` (exceeding `0.15` on 4 of 10 models: DeepSeek-Math-7B-RL `-0.152`, Llama-3-8B `-0.192`, DeepSeek-Math-7B-Instruct `-0.198`, Llama-3.1-8B `-0.216`; `PREREG` also noted `max |Delta XSC|` could exceed `0.05`, which it does at `0.216`).
  - S6: predicted a nonzero confident-wrong share (`0.01` to `0.05` of `P`) for every model; Mistral has `0/10` (`0.000`), and across models observed shares are `0.000` to `0.032` (7 of 10 models `< 0.01`). Predicted conditional wrong rate would be highest (`0.15` to `0.35`) for weak models (`mistral_7b`, `llama3_8b`); instead Mistral is lowest (`0.000`), Llama-3-8B is `0.051` (Llama-3.1-8B `0.023`), and RL-tuned DeepSeek-Math-7B-RL is highest (`0.073`).
  - S3 control: predicted `SC_plain` drops of `0.20` to `0.55` per model; observed `0.039` (`-0.0395`, Mistral) and `0.108` (`-0.1075`, Llama-3-8B) up to `0.518` (`-0.5182`, Qwen3-4B), so `[0.20, 0.55]` holds for the 8 stronger models (`0.214` to `0.518`) only.

## Caveats

- **S3 confound.** `SC_fr` includes a hand-written `pre_norm` step before Math-Verify, and four of the five edits (`\left(`/`\right)`, `$`, trailing period, `\dfrac`) are stripped verbatim by `pre_norm` (only deleting non-macro spaces reaches Math-Verify). S3 therefore tests the combination `pre_norm` plus Math-Verify, not Math-Verify alone, and it cannot say how the metric behaves on algebraic edits `pre_norm` does not know.
- **XSC pool.** Five of the 10 models are Qwen-family, so `XSC` agrees with a pool tilted to Qwen-style answers. Its gain over `SC_fr` under collapse is also partly mechanical: collapsing replaces a model's plurality with its sample 0, which lowers `XSC` for models whose majority vote beats their single sample.
- **Single-model collapse.** S5 collapses one model at a time and leaves the other nine clean. Several models collapsing together (a shared sampler bug) is not tested, and it would also fool `XSC`.
- **Scope.** One benchmark (MATH-500), final-answer tasks, `n = 16`, 10 models, one sampling seed per model. The 45 model pairs in each tau are not independent, and untied tau values move in steps of `2/45` (`0.044`; `D/45` moves in steps of `1/45`). The CIs are problem-cluster bootstraps and do not include generation noise across seeds.
- **Math-Verify timeouts.** The run logged 11 "Timeout during comparison" lines from Math-Verify. In `math_verify.verify()` (called only by `gold_ok` with `raise_on_error=False`), a comparison timeout catches `TimeoutException` and returns `False`, so `gold_ok` scores the pair as `0` (non-equivalent to gold). `SC_fr` (`canon_key`) never calls `verify()`—it calls `parse()` only, falling back to `"S:" + norm_plain(t)` on parse timeout—and in Experiment 08 `gold_ok` ran only on 10 empty-string baseline misses and the 29,878 `S4` cross-problem donor `pass@1_fr` checks, so these 11 timeouts have zero effect on `SC_fr`, `SC_plain`, `XSC`, `S1`–`S3`, `S5`–`S6`, or baseline `pass@1_fr`.
- **Level.** `SC_fr` rewards agreeing, not being right: its gap to `pass@1_fr` depends on model strength and training (RL), so raw values are not accuracies.
- **Not done:** GSM8K and the 13-model set (data only on skampere1, where exp 07 runs), and a prompt-echo bug injection (S7, suggested by QA, not in the frozen PREREG).

## Deviations from PREREG

None to the pass rules, predictions or seeds. After PREREG was fixed and before any outcome number existed, four display-only edits were made to `scripts/analyze_08.py` after the pre-run QA:

1. The S5 clean-rank table entry counts models with `SC_fr` above the weakest model's clean `SC_fr` (the first version hardcoded `M`).
2. The S4 right-panel y label now states the baseline 95% CI lower half-width.
3. In the S4 plot, a comment notes that models not detected up to `r = 0.50` plot at `0.60`.
4. The S6 quantity PREREG calls the "calibration gap" is named "level gap" in Figure S6 (`tables.md` writes `SC_fr minus pass@1_fr` directly), because it measures a level difference, not calibration. The definition (`SC_fr` minus `pass@1_fr`) is unchanged.

## Files

- `PREREG.md`, `README.md`, `scripts/analyze_08.py`, `scripts/sanity_helpers.py`, `scripts/test_08.py` (6 tests pass).
- `results/results.json`, `results/tables.md`, `results/seeds.json`, `results/fig_s1_repeat_stability.png` to `results/fig_s6_confident_wrongness.png`.
- Not committed: the three caches (`key_cache_08.json`, `gold_cache_08.json`, `equiv_classes_08.json`, 6.5 MB); `python experiments/08_sc_sanity_battery_start_01Dec2026/scripts/analyze_08.py --workers 6` rebuilds them in about 160 s.
- Reproduce: from the repo root, `python experiments/08_sc_sanity_battery_start_01Dec2026/scripts/analyze_08.py --workers 6`.
