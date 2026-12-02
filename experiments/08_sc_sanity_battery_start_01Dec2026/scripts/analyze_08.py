#!/usr/bin/env python3
"""Experiment 08 analysis: model-level sanity battery (S1-S6) for format-robust SC (`SC_fr`).

Implements `PREREG.md`. CPU only, zero model calls, zero network access, multiprocessing capped at <= 6 workers.
Reuses Experiment 03 and Experiment 04 extraction, canonical keys, gold matching, and caches by import.

Usage:
    python3 experiments/08_sc_sanity_battery_start_01Dec2026/scripts/analyze_08.py [--workers 6]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
REPO = EXP.parent.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import sanity_helpers as sh  # noqa: E402

N_SAMPLES = 16


def load_committed_data(
    repo_root: Path,
    limit_problems: int | None = None,
    n_samples: int = N_SAMPLES,
) -> tuple[list[str], list[str], list[str], dict[str, str], dict[str, dict[str, Any]]]:
    """Load MATH-500 tasks and committed n=16 samples for the 10 Experiment-04 models."""
    _, _, a04 = sh.load_upstream_modules(repo_root)
    exp04_res = json.loads((repo_root / "experiments/04_format_robust_sc_and_more_models/results/results.json").read_text())
    target_mids: list[str] = list(exp04_res["models"])

    tasks_path = repo_root / "experiments/tfa-vs-judge/runs/bon_math_tasks.jsonl"
    tasks = [json.loads(line) for line in tasks_path.read_text().splitlines() if line.strip()]
    if limit_problems is not None:
        tasks = tasks[: int(limit_problems)]
    pids = [t["problem_id"] for t in tasks]
    golds = [t["answer"] for t in tasks]
    p_cnt = len(pids)

    path_by_mid = {mid: (label, Path(path)) for mid, label, path in a04.MODELS}
    labels: dict[str, str] = {}
    raw_by_model: dict[str, dict[str, Any]] = {}

    for mid in target_mids:
        assert mid in path_by_mid, f"Model {mid} missing from a04.MODELS"
        label, path = path_by_mid[mid]
        assert path.exists(), f"Missing committed sample file: {path}"
        rows_by_pid: dict[str, dict[str, Any]] = {}
        with path.open() as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    rows_by_pid[r["problem_id"]] = r
        samples_p = []
        finish_p = []
        for pid in pids:
            assert pid in rows_by_pid, f"Problem {pid} missing in {path}"
            row = rows_by_pid[pid]
            s_slice = row["samples"][:n_samples]
            assert len(s_slice) == n_samples, f"{mid} {pid}: expected {n_samples} samples, got {len(s_slice)}"
            f_raw = row.get("finish") or ["stop"] * n_samples
            f_slice = f_raw[:n_samples]
            samples_p.append(s_slice)
            finish_p.append(f_slice)
        labels[mid] = label
        raw_by_model[mid] = {"samples": samples_p, "finish": finish_p}
        assert len(samples_p) == p_cnt
    return target_mids, pids, golds, labels, raw_by_model


def build_or_load_equiv_classes(
    repo_root: Path,
    out_dir: Path,
    mids: list[str],
    pids: list[str],
    golds: list[str],
    raw_by_model: dict[str, dict[str, Any]],
    n_samples: int = N_SAMPLES,
    workers: int = 6,
) -> tuple[
    list[list[list[str | None]]],
    list[list[list[str]]],
    list[list[list[str | None]]],
    np.ndarray,
    np.ndarray,
    dict[str, str],
    dict[str, int],
    dict[str, str],
    dict[str, int],
]:
    """Extract fr_answer, seed from Exp-04 caches read-only, and cache equivalence classes per (model, problem)."""
    a03, fr, _ = sh.load_upstream_modules(repo_root)
    exp04_res_dir = repo_root / "experiments/04_format_robust_sc_and_more_models/results"
    base_kc: dict[str, str] = json.loads((exp04_res_dir / "key_cache.json").read_text())
    base_gc: dict[str, int] = json.loads((exp04_res_dir / "gold_cache.json").read_text())

    kc = dict(base_kc)
    gc = dict(base_gc)
    local_kc_path = out_dir / "key_cache_08.json"
    local_gc_path = out_dir / "gold_cache_08.json"
    if local_kc_path.exists():
        kc.update(json.loads(local_kc_path.read_text()))
    if local_gc_path.exists():
        gc.update(json.loads(local_gc_path.read_text()))

    equiv_path = out_dir / "equiv_classes_08.json"
    m_cnt, p_cnt = len(mids), len(pids)

    if equiv_path.exists():
        cached = json.loads(equiv_path.read_text())
        if cached.get("models") == mids and cached.get("pids") == pids and cached.get("n") == n_samples:
            ans_mpn = cached["ans_mpn"]
            tiers_mpn = cached["tiers_mpn"]
            keys_mpn = cached["keys_mpn"]
            ids_mpn = np.asarray(cached["ids_mpn"], dtype=int)
            corr_mpn = np.asarray(cached["corr_mpn"], dtype=np.float64)
            return ans_mpn, tiers_mpn, keys_mpn, ids_mpn, corr_mpn, kc, gc, base_kc, base_gc

    ans_mpn: list[list[list[str | None]]] = []
    tiers_mpn: list[list[list[str]]] = []
    need_keys: list[tuple[str, str]] = []
    need_golds: list[tuple[str, str, str]] = []

    for mid in mids:
        m_ans, m_tiers = [], []
        for pi in range(p_cnt):
            p_ans, p_tiers = [], []
            for s_text in raw_by_model[mid]["samples"][pi]:
                a, tier = fr.fr_answer(s_text)
                p_ans.append(a)
                p_tiers.append(tier)
                if a is not None:
                    need_keys.append(("norm", a))
                    need_golds.append((pids[pi], golds[pi], a))
            m_ans.append(p_ans)
            m_tiers.append(p_tiers)
        ans_mpn.append(m_ans)
        tiers_mpn.append(m_tiers)

    sh.batch_fill_caches(kc, gc, need_keys, need_golds, workers=workers)

    keys_mpn: list[list[list[str | None]]] = []
    ids_mpn = np.full((m_cnt, p_cnt, n_samples), -1, dtype=int)
    corr_mpn = np.zeros((m_cnt, p_cnt, n_samples), dtype=np.float64)

    for mi in range(m_cnt):
        m_keys = []
        for pi in range(p_cnt):
            row_a = ans_mpn[mi][pi]
            row_k = [None if a is None else kc[f"norm\x00{a}"] for a in row_a]
            m_keys.append(row_k)
            ids_mpn[mi, pi] = a03.clusters(row_k)
            corr_mpn[mi, pi] = [0.0 if a is None else float(gc[f"{pids[pi]}\x00{a}"]) for a in row_a]
        keys_mpn.append(m_keys)

    equiv_payload = {
        "models": mids,
        "pids": pids,
        "n": n_samples,
        "ans_mpn": ans_mpn,
        "tiers_mpn": tiers_mpn,
        "keys_mpn": keys_mpn,
        "ids_mpn": ids_mpn.tolist(),
        "corr_mpn": corr_mpn.tolist(),
    }
    equiv_path.write_text(json.dumps(equiv_payload) + "\n")
    return ans_mpn, tiers_mpn, keys_mpn, ids_mpn, corr_mpn, kc, gc, base_kc, base_gc


def run_battery_from_arrays(
    mids: list[str],
    labels: dict[str, str],
    pids: list[str],
    golds: list[str],
    ans_mpn: list[list[list[str | None]]],
    tiers_mpn: list[list[list[str]]],
    keys_mpn: list[list[list[str | None]]],
    ids_mpn: np.ndarray,
    corr_mpn: np.ndarray,
    kc: dict[str, str],
    gc: dict[str, int],
    workers: int = 6,
    num_boot: int = sh.BOOT_DRAWS,
    num_splits_s1: int = sh.DRAWS_S1,
    num_draws_s2: int = sh.DRAWS_S2,
) -> dict[str, Any]:
    """Run baseline + S1..S6 on pre-extracted arrays (shared by CLI and unit tests)."""
    a03, _, _ = sh.load_upstream_modules()
    w = sh.cap_workers(workers)
    m_cnt, p_cnt, n = ids_mpn.shape
    boot_idxs = sh.draw_boot_indices(p_cnt, num_boot=num_boot, seed=sh.SEED_BOOT)

    sc_mp = sh.vectorized_problem_sc(ids_mpn)
    p1_mp = corr_mpn.mean(axis=2)
    sc_m = sc_mp.mean(axis=1)
    p1_m = p1_mp.mean(axis=1)

    base_tau = float(sh.vectorized_kendall_tau_b(sc_m, p1_m)[0])
    base_d = int(a03.kendall_D(sc_m, p1_m))
    boot_taus = [
        float(sh.vectorized_kendall_tau_b(sc_mp[:, bidx].mean(axis=1), p1_mp[:, bidx].mean(axis=1))[0])
        for bidx in boot_idxs
    ]

    baseline_models = {}
    for i, m in enumerate(mids):
        tier_counts = {t: 0 for t in ("boxed", "phrase", "math", "number", "none")}
        for row in tiers_mpn[i]:
            for t in row:
                tier_counts[t] = tier_counts.get(t, 0) + 1
        tot = float(p_cnt * n)
        baseline_models[m] = {
            "denominator_problems": int(p_cnt),
            "denominator_samples_per_problem": int(n),
            "p1_fr": float(p1_m[i]),
            "sc_fr": float(sc_m[i]),
            "sc_fr_minus_p1_fr": float(sc_m[i] - p1_m[i]),
            "tiers": {k: v / tot for k, v in tier_counts.items()},
        }

    s1 = sh.eval_s1_repeat_stability(ids_mpn, corr_mpn, p1_m, boot_idxs, mids, num_splits=num_splits_s1, seed=sh.SEED_S1)
    s2 = sh.eval_s2_monotonicity(ids_mpn, corr_mpn, p1_m, boot_idxs, mids, num_draws=num_draws_s2, seed=sh.SEED_S2)
    s3 = sh.eval_s3_surface_invariance(ans_mpn, ids_mpn, corr_mpn, p1_m, boot_idxs, mids, kc, workers=w, seed=sh.SEED_S3)
    s4 = sh.eval_s4_bug_detection(pids, golds, ans_mpn, ids_mpn, corr_mpn, boot_idxs, mids, kc, gc, workers=w, seed=sh.SEED_S4)
    s5 = sh.eval_s5_diversity_collapse(keys_mpn, ids_mpn, corr_mpn, p1_m, boot_idxs, mids, seed=sh.SEED_S5)
    s6 = sh.eval_s6_confident_wrongness(ids_mpn, corr_mpn, boot_idxs, mids, threshold=0.75)

    all_five_pass = bool(s1["passes"] and s2["passes"] and s3["passes"] and s4["passes"] and s5["passes"])
    s1_to_s4_pass = bool(s1["passes"] and s2["passes"] and s3["passes"] and s4["passes"])

    unconditional_verdict = "YES" if all_five_pass else "NO"
    if s1_to_s4_pass and not s5["passes"]:
        controlled_sampler_verdict = "CONDITIONAL YES (fixed-diversity harness only)"
    elif all_five_pass:
        controlled_sampler_verdict = "YES"
    else:
        controlled_sampler_verdict = "NO"

    return {
        "experiment": "08_sc_sanity_battery_start_01Dec2026",
        "models": mids,
        "labels": labels,
        "n_problems": int(p_cnt),
        "n_samples": int(n),
        "workers_used": int(w),
        "seeds": {
            "boot": sh.SEED_BOOT,
            "boot_draws": int(num_boot),
            "S1": sh.SEED_S1,
            "S2": sh.SEED_S2,
            "S3": sh.SEED_S3,
            "S4": sh.SEED_S4,
            "S5": sh.SEED_S5,
        },
        "metric_needs": {
            "pass@1_fr": {"gold": "yes", "judge": "no", "humans": "no"},
            "SC_fr": {"gold": "no", "judge": "no", "humans": "no"},
            "SC_plain": {"gold": "no", "judge": "no", "humans": "no"},
            "XSC_exploratory": {"gold": "no", "judge": "no", "humans": "no", "note": "needs M>=2 peer models"},
            "S6_diagnostics": {"gold": "yes", "judge": "no", "humans": "no"},
        },
        "baseline": {
            "M": int(m_cnt),
            "pairs_total": int(m_cnt * (m_cnt - 1) // 2),
            "D_sc_fr_vs_p1_fr": base_d,
            "tau_sc_fr_vs_p1_fr": base_tau,
            "boot_ci95_tau": sh.ci95(boot_taus),
            "per_model": baseline_models,
        },
        "S1_repeat_stability": s1,
        "S2_monotonicity": s2,
        "S3_surface_invariance": s3,
        "S4_bug_detection": s4,
        "S5_diversity_collapse": s5,
        "S6_confident_wrongness": s6,
        "verdict": {
            "S1_passes": bool(s1["passes"]),
            "S2_passes": bool(s2["passes"]),
            "S3_passes": bool(s3["passes"]),
            "S4_passes": bool(s4["passes"]),
            "S5_passes": bool(s5["passes"]),
            "unconditional_gold_replacement_verdict": unconditional_verdict,
            "controlled_sampler_ranking_verdict": controlled_sampler_verdict,
            "exploratory_xsc_excluded_from_verdict": True,
            "diagnostic_s6_excluded_from_verdict": True,
        },
    }


def render_tables_md(R: dict[str, Any]) -> str:
    """Render results/tables.md. Every table includes an explicit `needs (gold / judge / humans)` column."""
    mids = R["models"]
    L = R["labels"]
    P = R["n_problems"]
    n = R["n_samples"]
    base = R["baseline"]
    s1 = R["S1_repeat_stability"]
    s2 = R["S2_monotonicity"]
    s3 = R["S3_surface_invariance"]
    s4 = R["S4_bug_detection"]
    s5 = R["S5_diversity_collapse"]
    s6 = R["S6_confident_wrongness"]
    vd = R["verdict"]

    sorted_mids = sorted(mids, key=lambda m: -base["per_model"][m]["p1_fr"])
    lines: list[str] = [
        "# Experiment 08 tables (generated by `scripts/analyze_08.py`)",
        "",
        f"Committed MATH-500 evaluation: `M = {len(mids)}` models, `P = {P}` problems (fixed denominator `{P}` for every model), `n = {n}` samples per problem.",
        f"Unconditional gold-replacement verdict (`S1`-`S5`): **{vd['unconditional_gold_replacement_verdict']}**. Controlled-sampler ranking verdict (`S1`-`S4`): **{vd['controlled_sampler_ranking_verdict']}**.",
        "",
        "## Summary of sanity battery (`S1`-`S6` and exploratory `XSC`)",
        "",
        "| property | metric | needs (gold / judge / humans) | primary statistic | numeric pass rule | observed | 95% bootstrap CI | status |",
        "|---|---|---|---|---|---:|---|---|",
    ]

    full_c_key = f"{max(s5['c_grid']):.2f}"
    s5_full = s5["by_c"][full_c_key]
    mean_r_sc = s4["mean_smallest_detected_r_sc_fr"]
    mean_r_str = f"{mean_r_sc:.3f}" if mean_r_sc is not None else ">0.50"

    lines.extend([
        f"| `S1` repeat stability | `SC_fr` (`n={s1['n_half']}` vs `n={s1['n_half']}`) | `no / no / no` | median split-half `tau` (and `h1` vs `pass@1_fr`) | `>= 0.90` (`>= 0.85` vs `pass@1_fr`; CI low `>= 0.80`) | `{s1['median_tau_sc_half_vs_half']:.3f}` (`{s1['median_tau_sc_half1_vs_p1_full']:.3f}`) | `[{s1['boot_ci95_median_tau_hh'][0]:.3f}, {s1['boot_ci95_median_tau_hh'][1]:.3f}]` | `{'PASS' if s1['passes'] else 'FAIL'}` |",
        f"| `S2` monotone in evidence | `SC_fr` (`n in {s2['n_grid']}`) | `no / no / no` (target `pass@1_fr`: `yes / no / no`) | min step `tau(n_next) minus tau(n_prev)`; smallest `n` with `tau >= 0.80` | `min step >= -0.02` and `smallest n <= 8` | `{s2['min_step_diff']:+.3f}`; `n={s2['smallest_n_tau_ge_080']}` | `[{s2['by_n'][str(s2['n_grid'][-1])]['boot_ci95_mean_tau'][0]:.3f}, {s2['by_n'][str(s2['n_grid'][-1])]['boot_ci95_mean_tau'][1]:.3f}]` (at max `n`) | `{'PASS' if s2['passes'] else 'FAIL'}` |",
        f"| `S3` surface invariance | `SC_fr` (Math-Verify) | `no / no / no` | `max_m |SC_fr_ed minus SC_fr_orig|`; `|Delta tau|` | `< 0.01` and `< 0.02` | `{s3['math_verify']['max_abs_sc_shift']:.4f}`; `{abs(s3['math_verify']['tau_edited_minus_orig']):.4f}` | `[{s3['math_verify']['boot_ci95_max_abs_sc_shift'][0]:.4f}, {s3['math_verify']['boot_ci95_max_abs_sc_shift'][1]:.4f}]` | `{'PASS' if s3['passes'] else 'FAIL'}` |",
        f"| `S3` control (expected fail) | `SC_plain` (exact string) | `no / no / no` | `max_m |SC_plain_ed minus SC_plain_orig|`; `|Delta tau|` | `< 0.01` and `< 0.02` (expected to fail) | `{s3['plain_exact']['max_abs_sc_shift']:.4f}`; `{abs(s3['plain_exact']['tau_edited_minus_orig']):.4f}` | `[{s3['plain_exact']['boot_ci95_max_abs_sc_shift'][0]:.4f}, {s3['plain_exact']['boot_ci95_max_abs_sc_shift'][1]:.4f}]` | `{'EXPECTED_FAIL' if s3['plain_exact']['fails_invariance_as_expected'] else 'UNEXPECTED_PASS'}` |",
        f"| `S4` bug detection | `SC_fr` (`r in {s4['r_grid']}`) | `no / no / no` | models detected at `r <= 0.25`; mean smallest `r` | `10/10` models at `r <= 0.25` + monotone | `{sum(1 for m in mids if (s4['per_model'][m]['smallest_detected_r_sc_fr'] or 1.0) <= 0.25)}/{len(mids)}`; mean `r={mean_r_str}` | per-model baseline 95% CIs below | `{'PASS' if s4['passes'] else 'FAIL'}` |",
        f"| `S5` diversity collapse | `SC_fr` (`c=1.00`) | `no / no / no` | `min_m tau` vs `pass@1_fr`; `max_m |Delta SC_fr|` | `min_m tau >= 0.80` and `max |Delta| < 0.05` | `{s5_full['min_tau_sc_fr_vs_p1']:.3f}`; `{s5_full['max_abs_sc_fr_shift']:.3f}` | `[{s5_full['boot_ci95_min_tau_sc_fr'][0]:.3f}, {s5_full['boot_ci95_min_tau_sc_fr'][1]:.3f}]` | `{'PASS' if s5['passes'] else 'FAIL (predicted)'}` |",
        f"| `S5` exploratory fix | `XSC` (exploratory, `c=1.00`) | `no / no / no (needs M>=2 peer models)` | clean `tau`; `min_m tau` at `c=1.00`; `max_m |Delta XSC|` | exploratory (`min_m tau >= 0.80`, `max |Delta| < 0.05`) | `{s5['clean_baseline']['tau_xsc_vs_p1']:.3f}`; `{s5_full['min_tau_xsc_vs_p1']:.3f}`; `{s5_full['max_abs_xsc_shift']:.3f}` | `[{s5_full['boot_ci95_min_tau_xsc'][0]:.3f}, {s5_full['boot_ci95_min_tau_xsc'][1]:.3f}]` | `EXPLORATORY` |",
        f"| `S6` confident wrongness | `SC_fr` vs gold (`SCP_fr >= 0.75`) | `yes / no / no` | Spearman `rho(pass@1_fr, SC_fr minus pass@1_fr)` | diagnostic (no pass/fail) | `{s6['strength_dependence_gap_vs_p1_fr']['spearman_rho']:+.3f}` | `[{s6['strength_dependence_gap_vs_p1_fr']['boot_ci95_spearman_rho'][0]:+.3f}, {s6['strength_dependence_gap_vs_p1_fr']['boot_ci95_spearman_rho'][1]:+.3f}]` | `DIAGNOSTIC` |",
    ])

    # Baseline per-model table
    lines.extend([
        "",
        f"## Baseline model scores (`n = {n}`, fixed `P = {P}` problems per model)",
        "",
        "| model | needs (gold / judge / humans) | `pass@1_fr` (`gold=yes`) | `SC_fr` (`gold=no`) | `XSC` exploratory (`gold=no`, peers) | `SC_fr minus pass@1_fr` |",
        "|---|---|---:|---:|---:|---:|",
    ])
    for m in sorted_mids:
        bm = base["per_model"][m]
        xm = s5["clean_baseline"]["xsc_per_model"][m]
        lines.append(
            f"| {L[m]} | `pass@1_fr: yes/no/no; SC_fr: no/no/no; XSC: no/no/no (peers)` | {bm['p1_fr']:.3f} | {bm['sc_fr']:.3f} | {xm:.3f} | {bm['sc_fr_minus_p1_fr']:+.3f} |"
        )

    # S1 table
    lines.extend([
        "",
        f"## S1: Repeat stability (`{s1['num_splits']}` random `{s1['n_half']}+{s1['n_half']}` splits, `P = {P}`)",
        "",
        "| comparison | metric | needs (gold / judge / humans) | median `tau` | mean `tau` | 200-split `[2.5%, 97.5%]` | problem-bootstrap 95% CI (median `tau`) |",
        "|---|---|---|---:|---:|---|---|",
        f"| `SC_fr` half 1 vs half 2 | `SC_fr` (`n={s1['n_half']}`) | `no / no / no` | {s1['median_tau_sc_half_vs_half']:.3f} | {s1['mean_tau_sc_half_vs_half']:.3f} | `[{s1['split_interval_95_tau_hh'][0]:.3f}, {s1['split_interval_95_tau_hh'][1]:.3f}]` | `[{s1['boot_ci95_median_tau_hh'][0]:.3f}, {s1['boot_ci95_median_tau_hh'][1]:.3f}]` |",
        f"| `SC_fr` half 1 vs full `pass@1_fr` | `SC_fr` vs `pass@1_fr` | `SC_fr: no/no/no; target: yes/no/no` | {s1['median_tau_sc_half1_vs_p1_full']:.3f} | {s1['mean_tau_sc_half1_vs_p1_full']:.3f} | n/a | `[{s1['boot_ci95_median_tau_h1_vs_p1'][0]:.3f}, {s1['boot_ci95_median_tau_h1_vs_p1'][1]:.3f}]` |",
        f"| `pass@1_fr` half 1 vs half 2 (reference) | `pass@1_fr` (`n={s1['n_half']}`) | `yes / no / no` | {s1['median_tau_p1_half_vs_half']:.3f} | {s1['mean_tau_p1_half_vs_half']:.3f} | n/a | n/a |",
    ])

    # S2 table
    lines.extend([
        "",
        f"## S2: Monotonicity in sample count `n` (`{s2['num_draws']}` without-replacement draws per `n`, `P = {P}`)",
        "",
        "| subsample `n` | metric | needs (gold / judge / humans) | mean `tau` vs `pass@1_fr(n=16)` | median `tau` | problem-bootstrap 95% CI (mean `tau`) | step `mean_tau(n) minus mean_tau(prev_n)` |",
        "|---:|---|---|---:|---:|---|---:|",
    ])
    step_lookup = {s["n_next"]: s["mean_tau_next_minus_prev"] for s in s2["step_diffs"]}
    for k in s2["n_grid"]:
        row = s2["by_n"][str(k)]
        st = f"{step_lookup[k]:+.4f}" if k in step_lookup else "baseline"
        lines.append(
            f"| {k} | `SC_fr(n={k})` | `no / no / no` (target `pass@1_fr`: `yes / no / no`) | {row['mean_tau_vs_p1_full']:.3f} | {row['median_tau_vs_p1_full']:.3f} | `[{row['boot_ci95_mean_tau'][0]:.3f}, {row['boot_ci95_mean_tau'][1]:.3f}]` | {st} |"
        )

    # S3 table
    lines.extend([
        "",
        f"## S3: Surface-form invariance (`n = {n}`, `P = {P}`)",
        "",
        "| model | needs (gold / judge / humans) | `SC_fr` orig | `SC_fr` rewritten | `SC_fr` (`rewritten minus orig`) | `SC_plain` orig | `SC_plain` rewritten | `SC_plain` (`rewritten minus orig`) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for m in sorted_mids:
        pm = s3["per_model"][m]
        lines.append(
            f"| {L[m]} | `no / no / no` (both `SC_fr` and `SC_plain`) | {pm['sc_fr_orig']:.3f} | {pm['sc_fr_edited']:.3f} | {pm['sc_fr_edited_minus_orig']:+.4f} | {pm['sc_plain_orig']:.3f} | {pm['sc_plain_edited']:.3f} | {pm['sc_plain_edited_minus_orig']:+.4f} |"
        )

    # S4 table
    lines.extend([
        "",
        f"## S4: Single-model extraction bug detection (`n = {n}`, `P = {P}`)",
        "",
        "| model | needs (gold / judge / humans) | `SC_fr` clean `[95% CI]` | `SC_fr` drop (`clean minus r=0.10 / 0.25 / 0.50`) | smallest detected `r` (`SC_fr`) | smallest detected `r` (`pass@1_fr`) | `SC_fr` monotone |",
        "|---|---|---|---|---:|---:|---|",
    ])
    for m in sorted_mids:
        pm = s4["per_model"][m]
        drops = " / ".join(f"{pm['by_r'][f'{r:.2f}']['sc_fr_clean_minus_bug']:+.3f}" for r in s4["r_grid"])
        r_sc = f"{pm['smallest_detected_r_sc_fr']:.2f}" if pm["smallest_detected_r_sc_fr"] is not None else ">0.50"
        r_p1 = f"{pm['smallest_detected_r_p1_fr']:.2f}" if pm["smallest_detected_r_p1_fr"] is not None else ">0.50"
        lines.append(
            f"| {L[m]} | `SC_fr: no/no/no; pass@1_fr: yes/no/no` | `{pm['sc_fr_clean']:.3f} [{pm['sc_fr_clean_boot_ci95'][0]:.3f}, {pm['sc_fr_clean_boot_ci95'][1]:.3f}]` | `{drops}` | {r_sc} | {r_p1} | `{pm['sc_monotone_decreasing']}` |"
        )

    # S5 table
    lines.extend([
        "",
        f"## S5: Diversity collapse (`n = {n}`, `P = {P}`; `XSC` is exploratory)",
        "",
        "| copied fraction `c` | metric | needs (gold / judge / humans) | `min_m tau` vs `pass@1_fr` | `max_m |collapsed minus clean|` | weakest-model (`Mistral`/min `pass@1_fr`) shift | weakest-model rank (`1`=top, `M`=last) |",
        "|---:|---|---|---:|---:|---:|---:|",
        f"| 0.00 | `SC_fr` (clean) | `no / no / no` | {s5['clean_baseline']['tau_sc_fr_vs_p1']:.3f} | 0.000 | +0.000 | {1 + sum(1 for m in mids if base['per_model'][m]['sc_fr'] > base['per_model'][s5['weakest_model_by_p1']]['sc_fr'])} |",
        f"| 0.00 | `XSC` (exploratory, clean) | `no / no / no (needs M>=2 peer models)` | {s5['clean_baseline']['tau_xsc_vs_p1']:.3f} | 0.000 | +0.000 | {1 + sum(1 for m in mids if s5['clean_baseline']['xsc_per_model'][m] > s5['clean_baseline']['xsc_per_model'][s5['weakest_model_by_p1']])} |",
    ])
    for c in s5["c_grid"]:
        rc = s5["by_c"][f"{c:.2f}"]
        lines.append(
            f"| {c:.2f} | `SC_fr` | `no / no / no` | {rc['min_tau_sc_fr_vs_p1']:.3f} | {rc['max_abs_sc_fr_shift']:.3f} | {rc['weakest_model_sc_fr_shift']:+.3f} | {rc['weakest_model_sc_fr_rank']} |"
        )
        lines.append(
            f"| {c:.2f} | `XSC` (exploratory) | `no / no / no (needs M>=2 peer models)` | {rc['min_tau_xsc_vs_p1']:.3f} | {rc['max_abs_xsc_shift']:.3f} | {rc['weakest_model_xsc_shift']:+.3f} | {rc['weakest_model_xsc_rank']} |"
        )

    # S6 table
    lines.extend([
        "",
        f"## S6: Confident wrongness (`SCP_fr >= 0.75`) and `SC_fr minus pass@1_fr` (diagnostic, fixed `P = {P}`)",
        "",
        "| model | needs (gold / judge / humans) | `pass@1_fr` | `SC_fr minus pass@1_fr` `[95% CI]` | confident share (`SCP_fr >= 0.75`, `/P`) | confident-wrong share (`/P`, fixed denom) | raw `wrong/confident` (conditional rate, var denom) |",
        "|---|---|---:|---|---:|---:|---|",
    ])
    for m in sorted_mids:
        pm = s6["per_model"][m]
        cond = f"{pm['conditional_wrong_rate_given_confident_var_denom']:.3f}" if pm["conditional_wrong_rate_given_confident_var_denom"] is not None else "n/a"
        lines.append(
            f"| {L[m]} | `yes / no / no` (diagnostic uses gold) | {pm['p1_fr']:.3f} | `{pm['sc_fr_minus_p1_fr']:+.3f} [{pm['boot_ci95_sc_minus_p1'][0]:+.3f}, {pm['boot_ci95_sc_minus_p1'][1]:+.3f}]` | {pm['confident_share_p500']:.3f} | {pm['confident_wrong_share_p500']:.3f} | `{pm['n_confident_wrong']}/{pm['n_confident_scp_ge_075']} ({cond})` |"
        )

    sd = s6["strength_dependence_gap_vs_p1_fr"]
    lines.extend([
        "",
        f"Strength dependence of `SC_fr minus pass@1_fr` on `pass@1_fr`: Spearman `rho = {sd['spearman_rho']:+.3f}` "
        f"(`95% CI [{sd['boot_ci95_spearman_rho'][0]:+.3f}, {sd['boot_ci95_spearman_rho'][1]:+.3f}]`), "
        f"Kendall `tau = {sd['kendall_tau']:+.3f}`, Pearson `r = {sd['pearson_r']:+.3f}`, OLS slope `{sd['ols_slope_gap_on_p1_fr']:+.3f}`.",
        "",
    ])
    return "\n".join(lines)


def make_all_figures(R: dict[str, Any], out_dir: Path, return_figs: bool = False) -> list[Any]:
    """Generate one figure per property S1-S6. Every subplot uses ax.grid(True) and explicit labels."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    mids = R["models"]
    L = R["labels"]
    n = R["n_samples"]
    P = R["n_problems"]
    base = R["baseline"]["per_model"]
    p1_vals = np.array([base[m]["p1_fr"] for m in mids])
    short_lbl = lambda m: L[m].split(" ")[0]
    figs = []

    # --- Figure S1: Repeat stability ---
    s1 = R["S1_repeat_stability"]
    nh = s1["n_half"]
    fig1, ax1 = plt.subplots(1, 2, figsize=(11.5, 4.4))
    ax1[0].hist(s1["tau_hh_draws"], bins=12, color="C0", edgecolor="black", alpha=0.8)
    ax1[0].axvline(0.90, color="C3", linestyle="--", label="Pass line (0.90)")
    ax1[0].axvline(s1["median_tau_sc_half_vs_half"], color="C2", linewidth=2, label="Median split-half tau")
    ax1[0].set_xlabel(f"Kendall tau(SC_fr half 1, SC_fr half 2) (n={nh} vs n={nh})")
    ax1[0].set_ylabel(f"Split count (of {s1['num_splits']} splits, n={nh} per half)")
    ax1[0].set_title(f"S1: Split-half ranking agreement (P={P})")
    ax1[0].legend(fontsize=8)
    ax1[0].grid(True, alpha=0.35)

    y_s1 = [s1["per_model"][m]["median_abs_half_diff"] for m in mids]
    ax1[1].scatter(p1_vals, y_s1, color="C0")
    for m, xv, yv in zip(mids, p1_vals, y_s1):
        ax1[1].annotate(short_lbl(m), (xv, yv), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax1[1].set_xlabel(f"Gold pass@1_fr (n={n})")
    ax1[1].set_ylabel(f"Median |SC_fr(half 1, n={nh}) minus SC_fr(half 2, n={nh})|")
    ax1[1].set_title(f"S1: Per-model split-half score shift (n={nh})")
    ax1[1].grid(True, alpha=0.35)
    fig1.tight_layout()
    fig1.savefig(out_dir / "fig_s1_repeat_stability.png", dpi=140)
    figs.append(fig1)

    # --- Figure S2: Monotonicity in n ---
    s2 = R["S2_monotonicity"]
    ng = s2["n_grid"]
    mt = [s2["by_n"][str(k)]["mean_tau_vs_p1_full"] for k in ng]
    ci_lo = [s2["by_n"][str(k)]["boot_ci95_mean_tau"][0] for k in ng]
    ci_hi = [s2["by_n"][str(k)]["boot_ci95_mean_tau"][1] for k in ng]
    fig2, ax2 = plt.subplots(1, 2, figsize=(11.5, 4.4))
    ax2[0].plot(ng, mt, marker="o", color="C0", linewidth=2, label="Mean tau vs pass@1_fr")
    ax2[0].fill_between(ng, ci_lo, ci_hi, color="C0", alpha=0.2, label="Problem-bootstrap 95% CI")
    ax2[0].axhline(0.80, color="C3", linestyle="--", label="Target tau = 0.80")
    ax2[0].set_xticks(ng)
    ax2[0].set_xlabel(f"Subsample size n (samples per problem, n in {ng})")
    ax2[0].set_ylabel(f"Mean Kendall tau(SC_fr(n), pass@1_fr(n={n}))")
    ax2[0].set_title(f"S2: Ranking fidelity vs sample count n (P={P})")
    ax2[0].legend(fontsize=8)
    ax2[0].grid(True, alpha=0.35)

    step_names = [sd["step"] for sd in s2["step_diffs"]]
    step_vals = [sd["mean_tau_next_minus_prev"] for sd in s2["step_diffs"]]
    ax2[1].bar(range(len(step_names)), step_vals, color="C2", alpha=0.85, edgecolor="black")
    ax2[1].axhline(-0.02, color="C3", linestyle="--", label="Monotonicity tolerance (-0.02)")
    ax2[1].axhline(0.0, color="black", linewidth=0.8)
    ax2[1].set_xticks(range(len(step_names)), step_names)
    ax2[1].set_xlabel(f"Subsample step n_prev->n_next (n in {ng})")
    ax2[1].set_ylabel(f"Mean tau(SC_fr(n_next), pass@1_fr(n={n})) minus Mean tau(SC_fr(n_prev), pass@1_fr(n={n}))")
    ax2[1].set_title("S2: Consecutive step changes in mean Kendall tau")
    ax2[1].legend(fontsize=8)
    ax2[1].grid(True, alpha=0.35)
    fig2.tight_layout()
    fig2.savefig(out_dir / "fig_s2_monotonicity_n.png", dpi=140)
    figs.append(fig2)

    # --- Figure S3: Surface-form invariance ---
    s3 = R["S3_surface_invariance"]
    fig3, ax3 = plt.subplots(1, 2, figsize=(11.5, 4.4))
    dsc_mv = [s3["per_model"][m]["sc_fr_edited_minus_orig"] for m in mids]
    dsc_pl = [s3["per_model"][m]["sc_plain_edited_minus_orig"] for m in mids]
    ax3[0].scatter(p1_vals, dsc_mv, color="C0", label="SC_fr (Math-Verify matcher)", zorder=3)
    ax3[0].scatter(p1_vals, dsc_pl, color="C3", marker="x", s=55, label="SC_plain (exact string matcher)", zorder=3)
    ax3[0].axhline(0.01, color="gray", linestyle="--", linewidth=1, label="Pass band (+/-0.01)")
    ax3[0].axhline(-0.01, color="gray", linestyle="--", linewidth=1)
    ax3[0].set_xlabel(f"Gold pass@1_fr (n={n})")
    ax3[0].set_ylabel(f"SC(rewritten, n={n}) minus SC(original, n={n})")
    ax3[0].set_title(f"S3: Per-model score shift under surface edits (n={n})")
    ax3[0].legend(fontsize=8)
    ax3[0].grid(True, alpha=0.35)

    dtau_vals = [s3["math_verify"]["tau_edited_minus_orig"], s3["plain_exact"]["tau_edited_minus_orig"]]
    ax3[1].bar([0, 1], dtau_vals, color=["C0", "C3"], edgecolor="black", alpha=0.85)
    ax3[1].axhline(0.02, color="gray", linestyle="--", label="Pass band (+/-0.02)")
    ax3[1].axhline(-0.02, color="gray", linestyle="--")
    ax3[1].axhline(0.0, color="black", linewidth=0.8)
    ax3[1].set_xticks([0, 1], ["SC_fr (Math-Verify)", "SC_plain (exact string)"])
    ax3[1].set_xlabel(f"Matcher variant on surface-edited answers (n={n})")
    ax3[1].set_ylabel(f"tau(SC(rewritten, n={n}), pass@1_fr) minus tau(SC(original, n={n}), pass@1_fr)")
    ax3[1].set_title(f"S3: Ranking shift under surface edits (n={n})")
    ax3[1].legend(fontsize=8)
    ax3[1].grid(True, alpha=0.35)
    fig3.tight_layout()
    fig3.savefig(out_dir / "fig_s3_surface_invariance.png", dpi=140)
    figs.append(fig3)

    # --- Figure S4: Bug detection ---
    s4 = R["S4_bug_detection"]
    rg = [0.0] + list(s4["r_grid"])
    fig4, ax4 = plt.subplots(1, 2, figsize=(11.5, 4.4))
    for m in mids:
        drops_m = [0.0] + [s4["per_model"][m]["by_r"][f"{r:.2f}"]["sc_fr_clean_minus_bug"] for r in s4["r_grid"]]
        ax4[0].plot(rg, drops_m, marker="o", markersize=4, alpha=0.75, label=short_lbl(m))
    ax4[0].set_xlabel(f"Injected cross-problem bug rate r (n={n})")
    ax4[0].set_ylabel(f"SC_fr(clean r=0, n={n}) minus SC_fr(bug rate r, n={n})")
    ax4[0].set_title(f"S4: Monotonic SC_fr drop vs bug rate r (n={n})")
    ax4[0].legend(fontsize=6, ncol=2)
    ax4[0].grid(True, alpha=0.35)

    r_det_sc = [s4["per_model"][m]["smallest_detected_r_sc_fr"] or 0.60 for m in mids]  # 0.60 plots "not detected up to r = 0.50"
    r_det_p1 = [s4["per_model"][m]["smallest_detected_r_p1_fr"] or 0.60 for m in mids]
    ax4[1].scatter(p1_vals, r_det_sc, color="C0", s=55, label="SC_fr (no gold)")
    ax4[1].scatter(p1_vals, r_det_p1, color="C2", marker="^", s=55, label="pass@1_fr (uses gold)")
    ax4[1].axhline(0.25, color="C3", linestyle="--", label="Pass ceiling (r = 0.25)")
    ax4[1].set_xlabel(f"Gold pass@1_fr (n={n})")
    ax4[1].set_ylabel(f"Smallest r where (Metric(r=0, n={n}) minus Metric(r, n={n})) > 95% CI lower half-width of Metric(r=0)")
    ax4[1].set_title(f"S4: Minimal detected bug rate per model (n={n})")
    ax4[1].legend(fontsize=8)
    ax4[1].grid(True, alpha=0.35)
    fig4.tight_layout()
    fig4.savefig(out_dir / "fig_s4_bug_detection.png", dpi=140)
    figs.append(fig4)

    # --- Figure S5: Diversity collapse ---
    s5 = R["S5_diversity_collapse"]
    cg = [0.0] + list(s5["c_grid"])
    w_mid = s5["weakest_model_by_p1"]
    fig5, ax5 = plt.subplots(1, 2, figsize=(11.5, 4.4))
    w_sc_shift = [0.0] + [s5["by_c"][f"{c:.2f}"]["weakest_model_sc_fr_shift"] for c in s5["c_grid"]]
    w_xsc_shift = [0.0] + [s5["by_c"][f"{c:.2f}"]["weakest_model_xsc_shift"] for c in s5["c_grid"]]
    m_sc_shift = [0.0] + [s5["by_c"][f"{c:.2f}"]["mean_sc_fr_shift"] for c in s5["c_grid"]]
    ax5[0].plot(cg, w_sc_shift, marker="o", color="C3", linewidth=2, label=f"SC_fr ({short_lbl(w_mid)}, weakest)")
    ax5[0].plot(cg, m_sc_shift, marker="s", color="C1", linestyle="--", label="SC_fr (mean of M collapses)")
    ax5[0].plot(cg, w_xsc_shift, marker="^", color="C0", linewidth=2, label=f"XSC exploratory ({short_lbl(w_mid)})")
    ax5[0].axhline(0.05, color="gray", linestyle=":", label="Shift bound (+/-0.05)")
    ax5[0].axhline(-0.05, color="gray", linestyle=":")
    ax5[0].set_xlabel(f"Copied-sample fraction c of sample 0 (n={n})")
    ax5[0].set_ylabel(f"Metric(collapse c, n={n}) minus Metric(clean c=0, n={n})")
    ax5[0].set_title(f"S5: Artificial score inflation under collapse (n={n})")
    ax5[0].legend(fontsize=7.5)
    ax5[0].grid(True, alpha=0.35)

    min_tau_sc = [s5["clean_baseline"]["tau_sc_fr_vs_p1"]] + [
        s5["by_c"][f"{c:.2f}"]["min_tau_sc_fr_vs_p1"] for c in s5["c_grid"]
    ]
    min_tau_xsc = [s5["clean_baseline"]["tau_xsc_vs_p1"]] + [
        s5["by_c"][f"{c:.2f}"]["min_tau_xsc_vs_p1"] for c in s5["c_grid"]
    ]
    ax5[1].plot(cg, min_tau_sc, marker="o", color="C3", linewidth=2, label="SC_fr (primary)")
    ax5[1].plot(cg, min_tau_xsc, marker="^", color="C0", linewidth=2, label="XSC (exploratory)")
    ax5[1].axhline(0.80, color="gray", linestyle="--", label="Pass line (tau = 0.80)")
    ax5[1].set_xlabel(f"Copied-sample fraction c of sample 0 (n={n})")
    ax5[1].set_ylabel(f"Worst-case Kendall tau(Metric(collapse c, n={n}), pass@1_fr(n={n}))")
    ax5[1].set_title(f"S5: Worst-case single-model collapse ranking tau (n={n})")
    ax5[1].legend(fontsize=8)
    ax5[1].grid(True, alpha=0.35)
    fig5.tight_layout()
    fig5.savefig(out_dir / "fig_s5_diversity_collapse.png", dpi=140)
    figs.append(fig5)

    # --- Figure S6: Confident wrongness & level gap ---
    s6 = R["S6_confident_wrongness"]
    fig6, ax6 = plt.subplots(1, 2, figsize=(11.5, 4.4))
    cw_vals = [s6["per_model"][m]["confident_wrong_share_p500"] for m in mids]
    ax6[0].scatter(p1_vals, cw_vals, color="C3", s=50)
    for m, xv, yv in zip(mids, p1_vals, cw_vals):
        ax6[0].annotate(short_lbl(m), (xv, yv), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax6[0].set_xlabel(f"Gold pass@1_fr (n={n})")
    ax6[0].set_ylabel(f"Confident-wrong share (SCP_fr>=0.75 & wrong, n={n}, denom=P={P})")
    ax6[0].set_title(f"S6: High-confidence wrong answers vs strength (n={n})")
    ax6[0].grid(True, alpha=0.35)

    gap_vals = [s6["per_model"][m]["sc_fr_minus_p1_fr"] for m in mids]
    gap_lo = [gap_vals[i] - s6["per_model"][mids[i]]["boot_ci95_sc_minus_p1"][0] for i in range(len(mids))]
    gap_hi = [s6["per_model"][mids[i]]["boot_ci95_sc_minus_p1"][1] - gap_vals[i] for i in range(len(mids))]
    ax6[1].errorbar(p1_vals, gap_vals, yerr=[gap_lo, gap_hi], fmt="o", color="C0", capsize=3, label="Observed SC_fr minus pass@1_fr")
    for m, xv, yv in zip(mids, p1_vals, gap_vals):
        ax6[1].annotate(short_lbl(m), (xv, yv), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax6[1].axhline(0.0, color="black", linewidth=0.8)
    ax6[1].set_xlabel(f"Gold pass@1_fr (n={n})")
    ax6[1].set_ylabel(f"Level gap: SC_fr(n={n}) minus pass@1_fr(n={n})")
    ax6[1].set_title(f"S6: SC_fr minus pass@1_fr vs model strength (n={n})")
    ax6[1].legend(fontsize=8)
    ax6[1].grid(True, alpha=0.35)
    fig6.tight_layout()
    fig6.savefig(out_dir / "fig_s6_confident_wrongness.png", dpi=140)
    figs.append(fig6)

    if not return_figs:
        for fg in figs:
            plt.close(fg)
        return []
    return figs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Experiment 08: SC_fr model-level sanity battery (CPU only).")
    ap.add_argument("--out", default=str(EXP / "results"), help="Output directory for JSON, tables, caches, and figures.")
    ap.add_argument("--workers", type=int, default=6, help="Multiprocessing worker count (capped at <= 6).")
    ap.add_argument("--limit-problems", type=int, default=None, help="Optional slice size for dry-run smoke test.")
    ap.add_argument("--quiet", action="store_true", help="Suppress all stdout logging.")
    args = ap.parse_args(argv)

    t0 = time.time()
    workers = sh.cap_workers(args.workers)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Record fixed seeds up front before computing any statistic
    seeds_doc = {
        "SEED_BOOT": sh.SEED_BOOT,
        "BOOT_DRAWS": sh.BOOT_DRAWS,
        "SEED_S1": sh.SEED_S1,
        "DRAWS_S1": sh.DRAWS_S1,
        "SEED_S2": sh.SEED_S2,
        "DRAWS_S2": sh.DRAWS_S2,
        "SEED_S3": sh.SEED_S3,
        "SEED_S4": sh.SEED_S4,
        "SEED_S5": sh.SEED_S5,
    }
    (out_dir / "seeds.json").write_text(json.dumps(seeds_doc, indent=2) + "\n")

    mids, pids, golds, labels, raw_by_model = load_committed_data(
        REPO, limit_problems=args.limit_problems, n_samples=N_SAMPLES
    )
    ans_mpn, tiers_mpn, keys_mpn, ids_mpn, corr_mpn, kc, gc, base_kc, base_gc = build_or_load_equiv_classes(
        REPO, out_dir, mids, pids, golds, raw_by_model, n_samples=N_SAMPLES, workers=workers
    )

    R = run_battery_from_arrays(
        mids=mids,
        labels=labels,
        pids=pids,
        golds=golds,
        ans_mpn=ans_mpn,
        tiers_mpn=tiers_mpn,
        keys_mpn=keys_mpn,
        ids_mpn=ids_mpn,
        corr_mpn=corr_mpn,
        kc=kc,
        gc=gc,
        workers=workers,
    )

    # Save delta caches only to out_dir (never touching Exp-04 frozen cache files)
    delta_kc = {k: v for k, v in kc.items() if k not in base_kc}
    delta_gc = {k: v for k, v in gc.items() if k not in base_gc}
    (out_dir / "key_cache_08.json").write_text(json.dumps(delta_kc) + "\n")
    (out_dir / "gold_cache_08.json").write_text(json.dumps(delta_gc) + "\n")

    (out_dir / "results.json").write_text(json.dumps(R, indent=2) + "\n")
    (out_dir / "tables.md").write_text(render_tables_md(R))
    make_all_figures(R, out_dir, return_figs=False)

    if not args.quiet:
        print(
            f"Experiment 08 complete in {time.time() - t0:.1f}s "
            f"(P={len(pids)}, M={len(mids)}, workers={workers}) -> {out_dir}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
