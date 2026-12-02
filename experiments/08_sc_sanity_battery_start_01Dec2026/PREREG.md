# PREREG: experiment 08, model-level sanity battery for format-robust self-consistency (`SC_fr`)

Dated 12-01-2026 (Tue; folder `08_sc_sanity_battery_start_01Dec2026`). Written and fixed BEFORE any experiment-08 outcome number is computed.

Harness: CPU-only analysis (`python3`, `math-verify`, `numpy`, `scipy`, `matplotlib`; multiprocessing capped at `<= 6` workers). No model is sampled, no GPU is used, no LLM judge is called, and no API key is used. Every input sample file is already committed in this repository from single-call vLLM generation (`bf16`, `temperature = 1.0`, `top_p = 0.95`, `max_tokens = 1024`, `seed = 0`, boxed-answer prompt, `Qwen3` and `Qwen3.5` in non-thinking mode).

Disclosure: Before writing this file, the committed summary files of experiments 02, 03, 04, 06, and 07 (`README.md`, `RESULTS.md`, `PREREG.md`, and `experiments/04_format_robust_sc_and_more_models/results/results.json`) were read. Known baseline numbers on the 10 MATH-500 models at `n = 16` are `SC_fr` vs `pass@1_fr` Kendall `tau = 0.956` (`D = 1/45` discordant pairs) and per-model baseline `SC_fr` and `pass@1_fr` (`SC_fr minus pass@1_fr` ranging from `-0.089` to `-0.012`), plus experiment 03's 6-model strict-boxed split-half and `SCP >= 0.50` results. Zero experiment-08 outcome numbers (10-model `SC_fr` `S1`–`S6` battery values, `S2` subsample curves, `S3` surface-rewrite shifts, `S4` bug-injection drops, `S5` collapse curves and `XSC`, and `S6` `SCP_fr >= 0.75` confident-wrong shares) have been computed prior to fixing this file.

## Claim under test

> Goal (Brando, 11-24-2026): find a metric that **replaces the gold reference / target metrics** (human labels, boxed-answer accuracy, `pass@k`), where replacing LLM judges is a bonus, and **the more trustworthy the better**: a candidate must pass falsifiable sanity properties (repeat stability, monotonicity in evidence, surface-form invariance, bug detection, resistance to diversity collapse, and calibrated confidence), not merely correlate with gold on one clean run.

Experiments 03–06 showed that model-level format-robust self-consistency (`SC_fr`, needing no gold answer, no LLM judge, and no human labels) ranks 10–13 models like format-robust `pass@1_fr` (`tau = 0.90`–`0.96`). Experiment 08 tests whether that model-level ranking claim passes a five-property falsifiable sanity battery (`S1`–`S5`) plus one diagnostic check (`S6`) on the 10 committed MATH-500 models, and evaluates an exploratory cross-model fix (`XSC`) against diversity collapse (`S5`).

## Metrics and what each metric needs

Every table produced by `scripts/analyze_08.py` carries an explicit `needs (gold / judge / humans)` column matching this registry:

| metric | needs (gold / judge / humans) | role in experiment 08 |
|---|---|---|
| `pass@1_fr` | `yes / no / no` | Gold-using target ranking to replace (`n = 16` mean format-robust gold accuracy over `P = 500` problems) |
| `SC_fr` | `no / no / no` | Primary gold-free, judge-free, human-free candidate metric (mean format-robust pairwise answer agreement over `P = 500` problems) |
| `SC_plain` | `no / no / no` | Control matcher in `S3`: pairwise exact-string agreement on raw extracted answers without `pre_norm` or Math-Verify |
| `XSC` (exploratory) | `no / no / no (needs M>=2 peer models)` | Exploratory `S5` fix candidate: fraction of `P = 500` problems where model `m`'s plurality answer key matches the plurality key pooled across the other `M - 1` models; excluded from the primary verdict |
| `S6` diagnostics (`confident_wrong_share_p500`, `SC_fr minus pass@1_fr`) | `yes / no / no` | Gold-using diagnostic quantities quantifying high-confidence errors (`SCP_fr >= 0.75`) and level offset (`SC_fr minus pass@1_fr`) |

## Data, reused machinery, and fixed denominators

1. **Tasks (`P = 500`):** `experiments/tfa-vs-judge/runs/bon_math_tasks.jsonl` in file order (`problem_id`, `answer`).
2. **Models (`M = 10`, `n = 16` samples per problem):** Exact `models` list from `experiments/04_format_robust_sc_and_more_models/results/results.json`:
   `llama31_8b`, `qwen25_7b`, `qwen3_4b`, `qwen3_1p7b`, `dsmath_7b_rl`, `mistral_7b`, `qwen3_8b`, `qwen35_4b`, `llama3_8b`, `dsmath_7b_inst`.
   Sample files come from `experiments/tfa-vs-judge/runs/bon/` (`llama31_8b`, first 16 of 64 samples; missing `finish` field treated as `"stop"`), `experiments/03_model_level_ranking_sc/results/gen/` (5 models), and `experiments/04_format_robust_sc_and_more_models/results/gen/` (4 models).
3. **Reused code and read-only cache seeding (by import, no copied logic):**
   - Answer extraction: `fr_answer(text)` imported from `experiments/04_format_robust_sc_and_more_models/scripts/fr_extract.py` (primary variant `"fr"`, all `n = 16` samples retained regardless of `finish_reason`, matching experiment 04 primary).
   - Equivalence keys, gold check, clustering, and ranking statistics: `canon_key("norm", ans)`, `gold_ok(gold, ans)`, `clusters`, `problem_sc`, `scp`, `plurality_correct`, `kendall_D`, and `tau` (Kendall `tau_b`) imported from `experiments/03_model_level_ranking_sc/scripts/analyze.py`, and model metadata imported from `experiments/04_format_robust_sc_and_more_models/scripts/analyze.py`.
   - Caches: `experiments/04_format_robust_sc_and_more_models/results/key_cache.json` and `results/gold_cache.json` are read-only seeds (never modified); any new Math-Verify lookups from `S3` or `S4` are written only to `experiments/08_sc_sanity_battery_start_01Dec2026/results/`.
4. **No shrinking per-model denominators:**
   - Unextractable samples (`tier == "none"`, `ans is None`) map to cluster key `None` (cluster id `-1`), contribute `0` agreement and `0` gold correctness, and are NEVER dropped from `n`.
   - Every model-level score (`SC_fr`, `pass@1_fr`, `SC_plain`, `XSC`, `confident_share_p500`, `confident_wrong_share_p500`, and `SC_fr minus pass@1_fr`) averages over all `P = 500` problems (`denominator = 500` for every model). In `S6`, conditional `wrong_rate_given_confident` (`n_confident_wrong / n_confident`) is reported only alongside its raw integer counts `k/c` and never replaces the fixed-`P` rate.

## Fixed random seeds and problem-cluster bootstrap

All random number generators use `numpy.random.default_rng` with seeds fixed here before any run and written to `results/seeds.json`:

- `SEED_BOOT = 20261201`: problem-cluster bootstrap with `B = 2000` resamples of `{0, ..., P - 1}` of size `P` with replacement, drawn once (`rng_boot.integers(0, P, size=(2000, P))`) and shared across all models and metrics. All 95% confidence intervals use the `[2.5, 97.5]` percentile interval across the `B = 2000` bootstrap resamples.
- `SEED_S1 = 20261202`: 200 random `8 + 8` sample splits in `S1`.
- `SEED_S2 = 20261203`: 200 random without-replacement subsamples per `n in {2, 4, 8, 16}` in `S2`.
- `SEED_S3 = 20261204`: per-sample independent meaning-preserving surface edits in `S3`.
- `SEED_S4 = 20261205`: per-model cross-problem synthetic bug injection in `S4`.
- `SEED_S5 = 20261206`: partial diversity-collapse slot selection in `S5`.

Unless stated otherwise, the gold ranking endpoint is Kendall `tau` (`tau_b`) of the candidate metric's 10-model vector against the unperturbed `n = 16` `pass@1_fr` 10-model vector (`45` model pairs).

## Sanity battery definitions and numeric pass rules

### S1: Repeat stability (`8 + 8` split-half ranking agreement)

- **Procedure:** Draw `D_S1 = 200` independent splits using `SEED_S1 = 20261202`. In draw `d`, for each problem `p in {0, ..., P - 1}`, draw a random permutation of `{0, ..., 15}` (shared across models on problem `p`) and partition into `half_1 = perm[:8]` and `half_2 = perm[8:]`. Compute 10-model `SC_fr` on `half_1` (`n = 8`) and `half_2` (`n = 8`), their ranking agreement `tau(SC_fr_h1, SC_fr_h2)`, and `tau(SC_fr_h1, pass@1_fr_16)` against full `n = 16` `pass@1_fr` (plus `pass@1_fr` split-half `tau` as gold reference and per-model median `|SC_fr_h1 minus SC_fr_h2|`). Compute problem-cluster bootstrap 95% CIs (`B = 2000`) of the median `tau` statistics.
- **Numeric pass rule (`S1`):**
  1. `median_d tau(SC_fr_h1, SC_fr_h2) >= 0.90` across the 200 splits, AND
  2. `median_d tau(SC_fr_h1, pass@1_fr_16) >= 0.85`, AND
  3. Lower bound of the 2000-draw problem-bootstrap 95% CI on `median_d tau(SC_fr_h1, SC_fr_h2)` is `>= 0.80`.

### S2: Monotone in evidence (`n in {2, 4, 8, 16}` subsamples)

- **Procedure:** For each `n in {2, 4, 8, 16}`, draw `D_S2 = 200` subsamples of size `n` **without replacement** from `{0, ..., 15}` per problem (`SEED_S2 = 20261203`, shared sample indices across models on problem `p`; at `n = 16` every draw is the full 16-sample set). For each draw `d`, compute 10-model `SC_fr^(n, d)` and `tau(SC_fr^(n, d), pass@1_fr_16)` against the full `n = 16` `pass@1_fr` ranking. Let `mean_tau(n)` be the mean of `tau` over the 200 draws (also report `median_tau(n)` and problem-bootstrap 95% CIs of `mean_tau(n)`). Report `smallest_n_tau_ge_080 = min {n in {2, 4, 8, 16} : mean_tau(n) >= 0.80}` (Note: because `problem_sc` is a degree-2 U-statistic, `E[SC_fr^(n)(m)] = SC_fr^(16)(m)` is unbiased for all `n >= 2`, while variance decreases with `n`.)
- **Numeric pass rule (`S2`):**
  1. Monotone non-decreasing within `0.02` tolerance across all consecutive steps `(2 -> 4, 4 -> 8, 8 -> 16)`:
     `min_{k in {1,2,3}} (mean_tau(n_{k+1}) minus mean_tau(n_k)) >= -0.02`, AND
  2. `smallest_n_tau_ge_080 <= 8` (and `mean_tau(16) >= 0.80`).

### S3: Surface-form invariance (meaning-preserving answer rewrites)

- **Procedure:** For every non-`None` extracted answer string `a` (`n = 16`, all 10 models, `P = 500`), draw 5 independent Bernoulli(`0.5`) flags per sample (`SEED_S3 = 20261204`) corresponding to five meaning-preserving edits applied in canonical order:
  1. `\frac` `<->` `\dfrac` (swap `\dfrac` to `\frac` if present, else `\frac` to `\dfrac`),
  2. delete non-macro spaces (`re.sub(r"(?<![a-zA-Z\\])[ \t]+|[ \t]+(?![a-zA-Z])", "", s)` so spaces around numbers, operators, commas, and braces are removed without corrupting LaTeX control words such as `\sin x` or `\text{...}`),
  3. `\left(` `->` `(` (with matching `\right)` `->` `)` so parentheses remain balanced),
  4. add/remove trailing period (strip trailing `.` if present, else append `.`),
  5. wrap/unwrap `$` (strip outer `$...$` if present, else wrap as `$...$`).
  Because edits are toggled independently per sample, equivalent answers within the same problem take heterogeneous surface forms. Score both original and rewritten answers under (a) the Math-Verify matcher (`canon_key("norm", ...)`, yielding `SC_fr`) and (b) plain exact string equality (`s_1 == s_2`, yielding `SC_plain`). Also record a deterministic sensitivity where all 5 edits are applied to odd sample indices (`1, 3, ..., 15`) while even sample indices (`0, 2, ..., 14`) stay unchanged.
- **Numeric pass rule (`S3`):**
  1. Max absolute per-model shift under Math-Verify satisfies `max_m |SC_fr_edited(m) minus SC_fr_orig(m)| < 0.01`, AND
  2. Ranking shift against unperturbed `pass@1_fr` satisfies `|tau(SC_fr_edited, pass@1_fr) minus tau(SC_fr_orig, pass@1_fr)| < 0.02`.
  *(Diagnostic contrast, not required to pass: `SC_plain` is predicted to fail invariance with `max_m |SC_plain_edited(m) minus SC_plain_orig(m)| >= 0.01`, demonstrating why symbolic equivalence classes are necessary.)*

### S4: Single-model extraction bug detection

- **Procedure:** For ONE target model `m` at a time and bug rate `r in {0.10, 0.25, 0.50}` (`SEED_S4 = 20261205`), leave the other `M - 1 = 9` models clean and inject a synthetic extraction bug into model `m`: draw one random permutation of model `m`'s `P * n` `(p, i)` sample slots (nested across `r`) and replace the extracted answer of the first `round(r * P * n)` slots with a non-`None` extracted answer of model `m` drawn uniformly from a random other problem `q != p`. Recompute `SC_fr(m)` and `pass@1_fr(m)`.
  - **Detection criterion:** Let `[L_0(m), U_0(m)]` be the `[2.5, 97.5]` percentile problem-bootstrap 95% interval (`B = 2000`, `SEED_BOOT = 20261201`) of model `m`'s uncorrupted (`r = 0`) score. Metric `M in {SC_fr, pass@1_fr}` **detects** the bug on model `m` at rate `r` when `M_r(m) < L_0(m)` (equivalently, the drop `M_0(m) minus M_r(m)` exceeds the baseline 95% bootstrap lower half-width `M_0(m) minus L_0(m)`). Report for each metric the smallest `r in {0.10, 0.25, 0.50}` detected per model and averaged over the 10 models (recording `> 0.50` if undetected at `0.50`), plus 10-model Kendall `tau` when model `m` is corrupted.
- **Numeric pass rule (`S4`):**
  1. `SC_fr` falls strictly monotonically in `r` (`SC_fr_0(m) > SC_fr_0.10(m) > SC_fr_0.25(m) > SC_fr_0.50(m)`) for every model `m`, AND
  2. `SC_fr` detects the bug at `r <= 0.25` (`M_r(m) < L_0(m)` for some `r in {0.10, 0.25}`) for **every** one of the 10 models.

### S5: Diversity collapse (known failure mode) and exploratory `XSC`

- **Procedure:** For ONE model `m*` at a time and copied-sample fraction `c in {0.25, 0.50, 0.75, 1.00}` (`SEED_S5 = 20261206`), leave the other `M - 1 = 9` models at their original `n = 16` samples and collapse model `m*`: on each problem `p`, retain sample `0` and overwrite `round(c * n) - 1` randomly selected slots from `{1, ..., n - 1}` with copies of sample `0` (so total guaranteed copies of sample `0` is `round(c * n) in {4, 8, 12, 16}`; at `c = 1.00`, all 16 samples equal sample `0`, representing deterministic `temperature -> 0` decoding).
  - **Exploratory fix candidate `XSC` (labelled exploratory, NOT part of the frozen verdict):** For model `m` and problem `p`, let `k_plur(m, p)` be model `m`'s plurality valid canonical key across its `n` samples (`None` if all `n` are unextractable; ties broken by first occurrence in sample order `0..n-1`), and let `k_pool(-m, p)` be the plurality valid canonical key pooled across all `(M - 1) * n` samples of models `m' != m` (`None` if all are unextractable; ties broken by first occurrence in canonical model-list then sample order). Define `XSC(m, p) = 1` if `k_plur(m, p) is not None` and `k_plur(m, p) == k_pool(-m, p)`, else `0`, and `XSC(m) = mean_p XSC(m, p)` over all `P = 500` problems. Report whether `XSC` survives `S5` under the same numeric criteria below and whether baseline `XSC` (`c = 0`) still ranks like `pass@1_fr` (`tau >= 0.80`).
- **Numeric pass rule (`S5`, testing resistance to diversity collapse):**
  1. Under single-model full collapse (`c = 1.00`), worst-case ranking agreement across all 10 single-model collapses satisfies `min_{m*} tau(Metric^(c=1, m*), pass@1_fr) >= 0.80`, AND
  2. Max artificial score shift satisfies `max_{m*} |Metric^(c=1, m*)(m*) minus Metric^(c=0)(m*)| < 0.05`.
  *(Explicit frozen prediction below: **`SC_fr` FAILS `S5`** by jumping to `~1.00` and ranking the collapsed model first regardless of accuracy.)*

### S6: Confident wrongness and strength-dependent calibration gap (diagnostic, no pass/fail)

- **Procedure (diagnostic only; uses gold; excluded from pass/fail verdict):** For each model `m` over all `P = 500` problems (`n = 16`, fixed denominator `P = 500`):
  1. `confident_share_p500(m)`: fraction of the 500 problems where plurality share `SCP_fr(m, p) >= 0.75` (at least `12/16` samples in the same valid canonical cluster).
  2. `confident_wrong_share_p500(m)`: fraction of all 500 problems where `SCP_fr(m, p) >= 0.75` AND the plurality cluster is gold-wrong (`plurality_correct == 0`), with 2000-draw problem-bootstrap 95% CI. (Also report raw counts `n_confident_wrong / n_confident` and conditional `wrong_rate_given_confident`, flagged as variable-denominator.)
  3. Level gap `gap(m) = SC_fr(m) minus pass@1_fr(m)` (exact subtraction order: `SC_fr minus pass@1_fr`), with problem-bootstrap 95% CI.
  4. Test whether `SC_fr minus pass@1_fr` depends on model strength `pass@1_fr` across the 10 models via Spearman `rho`, Kendall `tau`, Pearson `r`, OLS slope, and comparison to binomial dispersion `-p * (1 - p)`.

## Frozen predictions, falsifiers, and meaning for "SC can replace gold"

1. **`S1` (Repeat stability) — Predicted PASS (90% confidence):**
   - *Prediction:* `median_d tau(SC_fr_h1, SC_fr_h2)` lands in `[0.91, 0.96]` (at most 1–2 flips among the close `Qwen2.5-7B` / `Qwen3-8B` / `Qwen3-4B` trio), `median_d tau(SC_fr_h1, pass@1_fr_16) >= 0.91`, and problem-bootstrap 95% lower bound `>= 0.84`.
   - *Falsified if:* `median_d tau(SC_fr_h1, SC_fr_h2) < 0.90`, `median_d tau(SC_fr_h1, pass@1_fr_16) < 0.85`, or bootstrap lower bound `< 0.80`.
   - *Meaning for replacing gold:* Passing confirms `n = 8`–`16` samples suffice for reproducible model ordering without gold; failing means `SC_fr` ranking noise across finite rollouts is too high to replace `pass@1_fr` at `n = 16`.
2. **`S2` (Monotone in evidence) — Predicted PASS (90% confidence):**
   - *Prediction:* `mean_tau(n)` increases monotonically from `n = 2` (`~0.82`–`0.90`) through `n = 4, 8, 16` (`0.956` at `n = 16`) with no step drop below `-0.02`, and `smallest_n_tau_ge_080` is `2` or `4` (strictly `<= 8`), while per-model mean `SC_fr` stays constant across `n` (U-statistic unbiasedness).
   - *Falsified if:* Any step drops by more than `0.02` (`mean_tau(n_{k+1}) minus mean_tau(n_k) < -0.02`) or `smallest_n_tau_ge_080 > 8`.
   - *Meaning for replacing gold:* Passing shows more rollout compute never degrades `SC_fr` ranking fidelity and even `n = 4`–`8` captures coarse leaderboard order; failing would indicate systematic multi-sample convergence toward shared wrong attractors that distort model order.
3. **`S3` (Surface-form invariance) — Predicted PASS for `SC_fr` (95% confidence) and FAIL for `SC_plain` (99% confidence):**
   - *Prediction:* Under Math-Verify (`canon_key("norm", ...)`), `max_m |SC_fr_edited minus SC_fr_orig| < 0.005` (`< 0.01`) and `|Delta tau| == 0.000` (`< 0.02`). Under plain exact string matching (`SC_plain`), per-model scores drop by `0.20`–`0.55` (`>> 0.01`).
   - *Falsified if:* `max_m |SC_fr_edited minus SC_fr_orig| >= 0.01` or `|Delta tau| >= 0.02` under Math-Verify (e.g., if `pre_norm` + Math-Verify fails to canonicalize edited LaTeX variants).
   - *Meaning for replacing gold:* Passing proves `SC_fr` measures mathematical agreement rather than LaTeX formatting habits, whereas `SC_plain`'s failure proves gold-free self-consistency still depends critically on a domain equivalence parser (`Math-Verify`), limiting immediate transfer to open-ended prose without an equivalence relation.
4. **`S4` (Bug detection) — Predicted PASS (85% confidence):**
   - *Prediction:* Both `SC_fr` and `pass@1_fr` drop strictly monotonically across `r in {0, 0.10, 0.25, 0.50}` (`SC_fr` scales roughly as `(1 - r)^2`, `pass@1_fr` as `(1 - r)`). `SC_fr` detects at `r = 0.10` for the 8–9 stronger models and at `r <= 0.25` for `mistral_7b` (`SC_fr = 0.069`, expected drop `~0.030` at `r = 0.25` vs `~0.015` bootstrap half-width), giving model-averaged minimal detected `r` in `[0.10, 0.13]`.
   - *Falsified if:* Any model (most plausibly `mistral_7b` due to floor `SC_fr = 0.069`) fails detection at `r = 0.25`, or monotonicity breaks.
   - *Meaning for replacing gold:* Passing shows `SC_fr` catches pipeline/extractor regressions without gold labels; failing on low-accuracy models would show `SC_fr` has a floor blind spot where broken weak models look indistinguishable from noisy weak models.
5. **`S5` (Diversity collapse) — Predicted FAIL for `SC_fr` (100% confidence); Exploratory `XSC` predicted to survive collapse (~80% confidence):**
   - *Prediction:* `SC_fr` **FAILS `S5`**: at `c = 1.00`, every collapsed model jumps to `SC_fr ~ 1.000` (`+0.931` shift for `mistral_7b`, `+0.314` for `qwen25_7b`), placing the collapsed model **1st of 10** regardless of accuracy and dropping `min_{m*} tau(SC_fr^(c=1, m*), pass@1_fr)` from `0.956` down to `~0.556` (when `mistral_7b` collapses). Even at `c = 0.75`, `mistral_7b` rises above `0.55` and overtakes most models. For **exploratory `XSC`**, clean `tau(XSC, pass@1_fr) >= 0.85`, and under `c = 1.00` collapsing `m*` replaces `m*`'s 16-sample plurality with sample `0` (slightly *lowering* rather than inflating `XSC(m*)` by `0.02`–`0.15`), keeping `mistral_7b` last and maintaining `min_{m*} tau(XSC^(c=1, m*), pass@1_fr) >= 0.80` (though `max |Delta XSC|` may exceed `0.05` downward for models where `maj@16 >> pass@1`, such as `dsmath_7b_rl`).
   - *Falsified if:* `SC_fr` somehow passes `S5` (mathematically impossible unless `sample 0` is almost always `tier == "none"`), OR (for the exploratory hypothesis) `XSC` ranks a collapsed weak model above stronger models or fails clean ranking (`tau < 0.80`).
   - *Meaning for replacing gold:* `SC_fr` failing `S5` proves **single-model self-consistency CANNOT unconditionally replace gold**: it confuses zero-entropy repetition (greedy decoding, temperature collapse, or over-sharpened RL policies) with truth. `SC_fr` is valid only when the evaluation harness controls decoding diversity across models; if exploratory `XSC` survives `S5`, cross-model peer consensus removes the single-model repetition exploit at the cost of requiring a diverse peer pool.
6. **`S6` (Confident wrongness & `SC_fr minus pass@1_fr` gap, diagnostic):**
   - *Prediction:* Every model has non-zero `confident_wrong_share_p500` (`~0.01`–`0.05` of all 500 problems, i.e., 5–25 problems per model where `>= 12/16` answers agree on a wrong value), while conditional `wrong_rate_given_confident` is highest (`~0.15`–`0.35`) for weak models (`mistral_7b`, `llama3_8b`) and lowest (`< 0.05`) for strong `Qwen` models. The gap `SC_fr minus pass@1_fr` is negative for all 10 models and follows a non-linear `-p(1 - p)` + entropy relationship (most negative `-0.07` to `-0.09` at mid-tier `pass@1_fr ~ 0.25`–`0.45`, smaller `-0.03` to `-0.04` at both extremes `0.10` and `0.72`, and anomalously near zero `-0.012` for RL-sharpened `dsmath_7b_rl`), yielding moderately positive overall correlation (`Spearman rho ~ +0.3` to `+0.6`) with `pass@1_fr`.
   - *Meaning for replacing gold:* Confirms `SC_fr` is an uncalibrated ordinal ranker whose level bias (`SC_fr minus pass@1_fr`) depends on both accuracy regime (`-p(1-p)`) and post-training policy entropy (RL vs SFT), so raw `SC_fr` differences cannot be read directly as `pass@1_fr` accuracy differences without calibration.

## Overall decision rule

- **Unconditional Gold-Replacement Verdict (`S1` and `S2` and `S3` and `S4` and `S5`):**
  - `YES`: `SC_fr` passes all five properties `S1`–`S5`.
  - `NO`: `SC_fr` fails at least one of `S1`–`S5` *(predicted: `NO`, falsified specifically by `S5` diversity collapse)*.
- **Controlled-Sampler Ranking Verdict (`S1` and `S2` and `S3` and `S4`):**
  - `CONDITIONAL YES (fixed-diversity harness only)`: `S1`, `S2`, `S3`, and `S4` all pass while `S5` fails — `SC_fr` is trustworthy as a gold-free model ranker only inside an evaluation setup that enforces matched positive-temperature sampling and checks policy diversity.
  - `NO`: any of `S1`, `S2`, `S3`, or `S4` fails.
- Exploratory `XSC` and diagnostic `S6` are reported in full and never alter either frozen verdict above.

## Deviations

Any change after fixing this file and recording its SHA-256 must be listed under `## Deviations` in `RESULTS.md` with its reason; the numeric pass rules and predictions above are never edited after outcome numbers exist.
