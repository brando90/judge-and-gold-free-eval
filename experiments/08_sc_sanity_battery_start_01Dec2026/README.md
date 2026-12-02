# Experiment 08: model-level sanity battery for format-robust self-consistency (`SC_fr`)

Started 12-01-2026 (`_start_01Dec2026`). Follows experiments 03, 04, and 06 (ranking agreement of format-robust self-consistency `SC_fr` with format-robust `pass@1_fr`) and extends the item-level sanity checks of experiment 02 (`P1`–`P5`) to the 10-model MATH-500 ranking claim.

- **Question:** Does model-level `SC_fr` (needs no gold answer, no LLM judge, and no human labels) pass five falsifiable sanity properties (`S1` repeat stability, `S2` monotonicity in sample count `n`, `S3` surface-form invariance, `S4` single-model extraction bug detection, `S5` diversity collapse) plus diagnostic `S6` (confident wrongness at plurality share `>= 0.75` and `SC_fr minus pass@1_fr` vs model strength) on the committed 10-model MATH-500 data (`n = 16`, `P = 500`)? Also evaluates exploratory cross-model agreement `XSC` on `S5`.
- **Harness and data:** CPU-only analysis (`python3`, Math-Verify, numpy, scipy, matplotlib; `<= 6` workers), zero model or judge calls. Reuses committed samples from `experiments/tfa-vs-judge/runs/bon/`, `experiments/03_model_level_ranking_sc/results/gen/`, and `experiments/04_format_robust_sc_and_more_models/results/gen/`, plus `fr_extract.py`, `analyze.py`, `key_cache.json`, and `gold_cache.json` by import and read-only cache seeding.
- **Files:** `PREREG.md` (fixed before any experiment-08 outcome number is computed), `scripts/sanity_helpers.py`, `scripts/analyze_08.py`, `scripts/test_08.py`, and (once executed) `results/results.json`, `results/tables.md`, `results/fig_s1_*.png`..`fig_s6_*.png`, `RESULTS.md`.
- **Reproduce:**
  - Unit tests (synthetic fixtures only): `python3 -m pytest experiments/08_sc_sanity_battery_start_01Dec2026/scripts/test_08.py -q`
  - Full 500-problem battery: `python3 experiments/08_sc_sanity_battery_start_01Dec2026/scripts/analyze_08.py`
