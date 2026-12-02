#!/usr/bin/env python3
"""Helper functions for Experiment 08: model-level sanity battery (S1-S6) for format-robust SC.

Reuses answer extraction, canonical keys, gold matching, clustering, and Kendall statistics by
importing from Experiment 03 (`scripts/analyze.py`) and Experiment 04 (`scripts/fr_extract.py`,
`scripts/analyze.py`). Pure CPU, zero model or network calls.
"""
from __future__ import annotations

import importlib.util
import re
import sys
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import pearsonr, spearmanr

SEED_BOOT = 20261201
BOOT_DRAWS = 2000
SEED_S1 = 20261202
DRAWS_S1 = 200
SEED_S2 = 20261203
DRAWS_S2 = 200
N_GRID_S2 = (2, 4, 8, 16)
SEED_S3 = 20261204
SEED_S4 = 20261205
R_GRID_S4 = (0.10, 0.25, 0.50)
SEED_S5 = 20261206
C_GRID_S5 = (0.25, 0.50, 0.75, 1.00)
MAX_WORKERS_CAP = 6

_UPSTREAM: dict[str, Any] = {}


def cap_workers(workers: int) -> int:
    """Enforce hard multiprocessing cap of at most 6 workers."""
    return min(MAX_WORKERS_CAP, max(1, int(workers)))


def load_upstream_modules(repo_root: Path | None = None) -> tuple[Any, Any, Any]:
    """Import a03, fr_extract, and a04 without copied code or clobbering sys.argv."""
    if "a03" in _UPSTREAM and "fr" in _UPSTREAM and "a04" in _UPSTREAM:
        return _UPSTREAM["a03"], _UPSTREAM["fr"], _UPSTREAM["a04"]
    root = repo_root or Path(__file__).resolve().parents[3]
    saved_argv = list(sys.argv)
    try:
        sys.argv = [saved_argv[0]] if saved_argv else ["analyze_08.py"]

        def _load_one(mod_name: str, path: Path):
            if mod_name in sys.modules:
                return sys.modules[mod_name]
            spec = importlib.util.spec_from_file_location(mod_name, path)
            assert spec is not None and spec.loader is not None, f"Cannot load {path}"
            mod = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = mod
            spec.loader.exec_module(mod)
            return mod

        a03 = _load_one("a03", root / "experiments/03_model_level_ranking_sc/scripts/analyze.py")
        fr = _load_one("fr_extract", root / "experiments/04_format_robust_sc_and_more_models/scripts/fr_extract.py")
        a04 = _load_one("a04", root / "experiments/04_format_robust_sc_and_more_models/scripts/analyze.py")
    finally:
        sys.argv = saved_argv
    _UPSTREAM.update(a03=a03, fr=fr, a04=a04)
    return a03, fr, a04


def _mp_key_job(item: tuple[str, str]) -> str:
    a03, _, _ = load_upstream_modules()
    return a03._key_job(item)


def _mp_gold_job(item: tuple[str, str]) -> int:
    a03, _, _ = load_upstream_modules()
    return a03._gold_job(item)


def batch_fill_caches(
    kc: dict[str, str],
    gc: dict[str, int],
    need_keys: list[tuple[str, str]],
    need_golds: list[tuple[str, str, str]],
    workers: int = 6,
) -> tuple[int, int]:
    """Fill missing ('norm', ans) keys and (pid, gold, ans) checks using <= 6 workers."""
    w = cap_workers(workers)
    k_todo = sorted({(mode, a) for mode, a in need_keys if a is not None and f"{mode}\x00{a}" not in kc})
    g_map: dict[tuple[str, str], str] = {}
    for pid, gold_str, a in need_golds:
        if a is not None and f"{pid}\x00{a}" not in gc:
            g_map[(pid, a)] = gold_str
    g_todo = sorted(g_map.keys())
    if not k_todo and not g_todo:
        return 0, 0
    if w == 1 or (len(k_todo) + len(g_todo) < 16):
        for mode, a in k_todo:
            kc[f"{mode}\x00{a}"] = _mp_key_job((mode, a))
        for pid, a in g_todo:
            gc[f"{pid}\x00{a}"] = _mp_gold_job((g_map[(pid, a)], a))
    else:
        with Pool(w) as pool:
            if k_todo:
                k_res = pool.map(_mp_key_job, k_todo, chunksize=max(1, min(200, len(k_todo) // w + 1)))
                for (mode, a), val in zip(k_todo, k_res):
                    kc[f"{mode}\x00{a}"] = val
            if g_todo:
                g_jobs = [(g_map[(pid, a)], a) for pid, a in g_todo]
                g_res = pool.map(_mp_gold_job, g_jobs, chunksize=max(1, min(200, len(g_jobs) // w + 1)))
                for (pid, a), val in zip(g_todo, g_res):
                    gc[f"{pid}\x00{a}"] = int(val)
    return len(k_todo), len(g_todo)


def vectorized_problem_sc(ids: np.ndarray) -> np.ndarray:
    """Pairwise agreement rate matching a03.problem_sc along the last axis; fixed denominator n*(n-1)."""
    n = ids.shape[-1]
    if n < 2:
        return np.zeros(ids.shape[:-1], dtype=np.float64)
    valid = ids >= 0
    eq = (ids[..., :, None] == ids[..., None, :]) & valid[..., :, None]
    off_diag_matches = eq.sum(axis=(-2, -1)) - valid.sum(axis=-1)
    return off_diag_matches.astype(np.float64) / float(n * (n - 1))


def vectorized_kendall_tau_b(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Exact Kendall tau-b along the last axis (models M), matching scipy.stats.kendalltau and a03.tau."""
    x2 = np.asarray(x, dtype=np.float64)
    y2 = np.asarray(y, dtype=np.float64)
    if x2.ndim == 1:
        x2 = x2[None, :]
    if y2.ndim == 1:
        y2 = y2[None, :]
    m = x2.shape[-1]
    if m < 2:
        return np.zeros(max(x2.shape[0], y2.shape[0]), dtype=np.float64)
    ii, jj = np.triu_indices(m, k=1)
    sx = np.sign(x2[:, ii] - x2[:, jj])
    sy = np.sign(y2[:, ii] - y2[:, jj])
    num = (sx * sy).sum(axis=1)
    nx = (sx != 0).sum(axis=1).astype(np.float64)
    ny = (sy != 0).sum(axis=1).astype(np.float64)
    denom = np.sqrt(nx * ny)
    out = np.zeros_like(denom, dtype=np.float64)
    np.divide(num, denom, out=out, where=denom > 0)
    return out


def draw_boot_indices(num_problems: int, num_boot: int = BOOT_DRAWS, seed: int = SEED_BOOT) -> np.ndarray:
    """Problem-cluster bootstrap index matrix of shape (num_boot, num_problems)."""
    rng = np.random.default_rng(seed)
    return rng.integers(0, num_problems, size=(num_boot, num_problems))


def ci95(vals: np.ndarray | list[float]) -> list[float]:
    arr = np.asarray(vals, dtype=np.float64)
    return [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]


def apply_surface_edits(ans: str, flags: np.ndarray | list[bool]) -> str:
    """Apply subset of the 5 meaning-preserving surface edits in canonical order."""
    s = ans
    if flags[0]:
        if "\\dfrac" in s:
            s = s.replace("\\dfrac", "\\frac")
        elif "\\frac" in s:
            s = s.replace("\\frac", "\\dfrac")
    if flags[1]:
        s = re.sub(r"(?<![a-zA-Z\\])[ \t]+|[ \t]+(?![a-zA-Z])", "", s)
    if flags[2]:
        s = s.replace("\\left(", "(").replace("\\right)", ")")
    if flags[3]:
        s = s[:-1].rstrip() if s.endswith(".") else s + "."
    if flags[4]:
        if len(s) >= 2 and s.startswith("$") and s.endswith("$"):
            s = s[1:-1].strip()
        else:
            s = "$" + s + "$"
    return s


def plurality_key_from_list(keys: list[str | None]) -> str | None:
    """Plurality valid key; ties broken by first occurrence in list order (matches a03.plurality_correct)."""
    counts: dict[str, int] = {}
    for k in keys:
        if k is not None:
            counts[k] = counts.get(k, 0) + 1
    if not counts:
        return None
    best_key: str | None = None
    best_cnt = -1
    for k, cnt in counts.items():
        if cnt > best_cnt:
            best_cnt = cnt
            best_key = k
    return best_key


def eval_s1_repeat_stability(
    ids_mpn: np.ndarray,
    corr_mpn: np.ndarray,
    p1_full_m: np.ndarray,
    boot_idxs: np.ndarray,
    mids: list[str],
    num_splits: int = DRAWS_S1,
    seed: int = SEED_S1,
) -> dict[str, Any]:
    """S1: 200 random (n/2)+(n/2) splits; median tau between halves and vs full pass@1_fr."""
    m_cnt, p_cnt, n = ids_mpn.shape
    assert n >= 2 and n % 2 == 0, f"n must be positive even, got {n}"
    half = n // 2
    rng = np.random.default_rng(seed)

    sc_h1 = np.zeros((num_splits, m_cnt, p_cnt), dtype=np.float64)
    sc_h2 = np.zeros((num_splits, m_cnt, p_cnt), dtype=np.float64)
    p1_h1 = np.zeros((num_splits, m_cnt, p_cnt), dtype=np.float64)
    p1_h2 = np.zeros((num_splits, m_cnt, p_cnt), dtype=np.float64)

    base = np.broadcast_to(np.arange(n), (p_cnt, n))
    p_idx = np.arange(p_cnt)[:, None]
    for d in range(num_splits):
        perm = rng.permuted(base, axis=1)
        idx1, idx2 = perm[:, :half], perm[:, half:]
        ids1 = ids_mpn[:, p_idx, idx1]
        ids2 = ids_mpn[:, p_idx, idx2]
        sc_h1[d] = vectorized_problem_sc(ids1)
        sc_h2[d] = vectorized_problem_sc(ids2)
        p1_h1[d] = corr_mpn[:, p_idx, idx1].mean(axis=-1)
        p1_h2[d] = corr_mpn[:, p_idx, idx2].mean(axis=-1)

    sc_m1 = sc_h1.mean(axis=2)  # (D, M)
    sc_m2 = sc_h2.mean(axis=2)  # (D, M)
    p1_m1 = p1_h1.mean(axis=2)
    p1_m2 = p1_h2.mean(axis=2)

    tau_hh = vectorized_kendall_tau_b(sc_m1, sc_m2)
    tau_h1_p1 = vectorized_kendall_tau_b(sc_m1, p1_full_m[None, :])
    tau_p1_hh = vectorized_kendall_tau_b(p1_m1, p1_m2)

    # Problem-cluster bootstrap of median split-half tau and median h1-vs-pass@1_fr tau
    boot_med_hh = np.zeros(len(boot_idxs), dtype=np.float64)
    boot_med_h1_p1 = np.zeros(len(boot_idxs), dtype=np.float64)
    p1_mp = corr_mpn.mean(axis=2)
    for b, bidx in enumerate(boot_idxs):
        b_m1 = sc_h1[:, :, bidx].mean(axis=2)
        b_m2 = sc_h2[:, :, bidx].mean(axis=2)
        b_p1 = p1_mp[:, bidx].mean(axis=1)
        boot_med_hh[b] = float(np.median(vectorized_kendall_tau_b(b_m1, b_m2)))
        boot_med_h1_p1[b] = float(np.median(vectorized_kendall_tau_b(b_m1, b_p1[None, :])))

    med_tau_hh = float(np.median(tau_hh))
    med_tau_h1_p1 = float(np.median(tau_h1_p1))
    hh_ci = ci95(boot_med_hh)
    h1_p1_ci = ci95(boot_med_h1_p1)

    abs_half_diff = np.abs(sc_m1 - sc_m2)  # (D, M)
    per_model = {
        mids[i]: {
            "median_abs_half_diff": float(np.median(abs_half_diff[:, i])),
            "mean_sc_half1": float(sc_m1[:, i].mean()),
            "mean_sc_half2": float(sc_m2[:, i].mean()),
            "median_signed_half1_minus_half2": float(np.median(sc_m1[:, i] - sc_m2[:, i])),
        }
        for i in range(m_cnt)
    }

    passes = bool(med_tau_hh >= 0.90 and med_tau_h1_p1 >= 0.85 and hh_ci[0] >= 0.80)
    return {
        "n_full": int(n),
        "n_half": int(half),
        "num_splits": int(num_splits),
        "seed": int(seed),
        "median_tau_sc_half_vs_half": med_tau_hh,
        "mean_tau_sc_half_vs_half": float(np.mean(tau_hh)),
        "split_interval_95_tau_hh": ci95(tau_hh),
        "boot_ci95_median_tau_hh": hh_ci,
        "median_tau_sc_half1_vs_p1_full": med_tau_h1_p1,
        "mean_tau_sc_half1_vs_p1_full": float(np.mean(tau_h1_p1)),
        "boot_ci95_median_tau_h1_vs_p1": h1_p1_ci,
        "median_tau_p1_half_vs_half": float(np.median(tau_p1_hh)),
        "mean_tau_p1_half_vs_half": float(np.mean(tau_p1_hh)),
        "tau_hh_draws": [float(v) for v in tau_hh],
        "per_model": per_model,
        "pass_rule": "median_tau_hh >= 0.90 AND median_tau_h1_vs_p1 >= 0.85 AND boot_ci95_low(median_tau_hh) >= 0.80",
        "passes": passes,
    }


def eval_s2_monotonicity(
    ids_mpn: np.ndarray,
    corr_mpn: np.ndarray,
    p1_full_m: np.ndarray,
    boot_idxs: np.ndarray,
    mids: list[str],
    n_grid: tuple[int, ...] = N_GRID_S2,
    num_draws: int = DRAWS_S2,
    seed: int = SEED_S2,
) -> dict[str, Any]:
    """S2: Subsample sizes n in {2,4,8,16} (200 draws without replacement); tau vs full pass@1_fr."""
    m_cnt, p_cnt, n_max = ids_mpn.shape
    grid = [int(k) for k in n_grid if 2 <= k <= n_max]
    rng = np.random.default_rng(seed)
    base = np.broadcast_to(np.arange(n_max), (p_cnt, n_max))
    p_idx = np.arange(p_cnt)[:, None]
    p1_mp = corr_mpn.mean(axis=2)

    by_n: dict[str, Any] = {}
    mean_taus: list[float] = []
    boot_mean_taus_by_n: dict[int, np.ndarray] = {}

    for k in grid:
        sc_draws = np.zeros((num_draws, m_cnt, p_cnt), dtype=np.float64)
        for d in range(num_draws):
            if k == n_max:
                sub = base
            else:
                sub = rng.permuted(base, axis=1)[:, :k]
            sc_draws[d] = vectorized_problem_sc(ids_mpn[:, p_idx, sub])
        sc_dm = sc_draws.mean(axis=2)  # (D, M)
        taus_d = vectorized_kendall_tau_b(sc_dm, p1_full_m[None, :])

        boot_mt = np.zeros(len(boot_idxs), dtype=np.float64)
        for b, bidx in enumerate(boot_idxs):
            b_sc = sc_draws[:, :, bidx].mean(axis=2)
            b_p1 = p1_mp[:, bidx].mean(axis=1)
            boot_mt[b] = float(np.mean(vectorized_kendall_tau_b(b_sc, b_p1[None, :])))
        boot_mean_taus_by_n[k] = boot_mt

        mt = float(np.mean(taus_d))
        mean_taus.append(mt)
        by_n[str(k)] = {
            "n": k,
            "mean_tau_vs_p1_full": mt,
            "median_tau_vs_p1_full": float(np.median(taus_d)),
            "draw_interval_95_tau": ci95(taus_d),
            "boot_ci95_mean_tau": ci95(boot_mt),
            "per_model_mean_sc": {mids[i]: float(sc_dm[:, i].mean()) for i in range(m_cnt)},
        }

    step_diffs = []
    for idx in range(len(grid) - 1):
        k_prev, k_next = grid[idx], grid[idx + 1]
        diff = mean_taus[idx + 1] - mean_taus[idx]
        boot_diff = boot_mean_taus_by_n[k_next] - boot_mean_taus_by_n[k_prev]
        step_diffs.append({
            "step": f"{k_prev}->{k_next}",
            "n_prev": k_prev,
            "n_next": k_next,
            "mean_tau_next_minus_prev": float(diff),
            "boot_ci95_diff": ci95(boot_diff),
        })

    min_step = min((s["mean_tau_next_minus_prev"] for s in step_diffs), default=0.0)
    qualifying = [k for k, mt in zip(grid, mean_taus) if mt >= 0.80]
    smallest_n = int(min(qualifying)) if qualifying else None
    passes = bool(min_step >= -0.02 and smallest_n is not None and smallest_n <= 8 and mean_taus[-1] >= 0.80)
    return {
        "n_grid": grid,
        "num_draws": int(num_draws),
        "seed": int(seed),
        "by_n": by_n,
        "step_diffs": step_diffs,
        "min_step_diff": float(min_step),
        "smallest_n_tau_ge_080": smallest_n,
        "pass_rule": "min_step_diff >= -0.02 AND smallest_n_tau_ge_080 <= 8 AND mean_tau(max_n) >= 0.80",
        "passes": passes,
    }


def eval_s3_surface_invariance(
    ans_mpn: list[list[list[str | None]]],
    orig_ids_mpn: np.ndarray,
    corr_mpn: np.ndarray,
    p1_full_m: np.ndarray,
    boot_idxs: np.ndarray,
    mids: list[str],
    kc: dict[str, str],
    workers: int = 6,
    seed: int = SEED_S3,
) -> dict[str, Any]:
    """S3: Meaning-preserving surface rewrites under Math-Verify vs plain exact string equality."""
    a03, _, _ = load_upstream_modules()
    m_cnt, p_cnt, n = orig_ids_mpn.shape
    rng = np.random.default_rng(seed)

    edited_ans: list[list[list[str | None]]] = []
    odd_ans: list[list[list[str | None]]] = []
    need_keys: list[tuple[str, str]] = []
    all_true = [True, True, True, True, True]

    for mi in range(m_cnt):
        m_ed, m_odd = [], []
        for pi in range(p_cnt):
            p_ed, p_odd = [], []
            for si in range(n):
                a = ans_mpn[mi][pi][si]
                flags = rng.integers(0, 2, size=5).astype(bool)
                if a is None:
                    p_ed.append(None)
                    p_odd.append(None)
                else:
                    ae = apply_surface_edits(a, flags)
                    ao = apply_surface_edits(a, all_true) if (si % 2 == 1) else a
                    p_ed.append(ae)
                    p_odd.append(ao)
                    need_keys.append(("norm", ae))
                    need_keys.append(("norm", ao))
            m_ed.append(p_ed)
            m_odd.append(p_odd)
        edited_ans.append(m_ed)
        odd_ans.append(m_odd)

    new_k, _ = batch_fill_caches(kc, {}, need_keys, [], workers=workers)

    ed_ids = np.full((m_cnt, p_cnt, n), -1, dtype=int)
    odd_ids = np.full((m_cnt, p_cnt, n), -1, dtype=int)
    plain_orig_ids = np.full((m_cnt, p_cnt, n), -1, dtype=int)
    plain_ed_ids = np.full((m_cnt, p_cnt, n), -1, dtype=int)

    for mi in range(m_cnt):
        for pi in range(p_cnt):
            ed_ids[mi, pi] = a03.clusters([None if a is None else kc[f"norm\x00{a}"] for a in edited_ans[mi][pi]])
            odd_ids[mi, pi] = a03.clusters([None if a is None else kc[f"norm\x00{a}"] for a in odd_ans[mi][pi]])
            plain_orig_ids[mi, pi] = a03.clusters(["RAW:" + a if a is not None else None for a in ans_mpn[mi][pi]])
            plain_ed_ids[mi, pi] = a03.clusters(["RAW:" + a if a is not None else None for a in edited_ans[mi][pi]])

    sc_orig_mp = vectorized_problem_sc(orig_ids_mpn)
    sc_ed_mp = vectorized_problem_sc(ed_ids)
    sc_odd_mp = vectorized_problem_sc(odd_ids)
    pl_orig_mp = vectorized_problem_sc(plain_orig_ids)
    pl_ed_mp = vectorized_problem_sc(plain_ed_ids)

    sc_orig_m = sc_orig_mp.mean(axis=1)
    sc_ed_m = sc_ed_mp.mean(axis=1)
    sc_odd_m = sc_odd_mp.mean(axis=1)
    pl_orig_m = pl_orig_mp.mean(axis=1)
    pl_ed_m = pl_ed_mp.mean(axis=1)

    tau_sc_orig = float(vectorized_kendall_tau_b(sc_orig_m, p1_full_m)[0])
    tau_sc_ed = float(vectorized_kendall_tau_b(sc_ed_m, p1_full_m)[0])
    tau_sc_odd = float(vectorized_kendall_tau_b(sc_odd_m, p1_full_m)[0])
    tau_pl_orig = float(vectorized_kendall_tau_b(pl_orig_m, p1_full_m)[0])
    tau_pl_ed = float(vectorized_kendall_tau_b(pl_ed_m, p1_full_m)[0])

    p1_mp = corr_mpn.mean(axis=2)
    boot_dtau_sc = np.zeros(len(boot_idxs), dtype=np.float64)
    boot_dtau_pl = np.zeros(len(boot_idxs), dtype=np.float64)
    boot_max_dsc = np.zeros(len(boot_idxs), dtype=np.float64)
    boot_max_dpl = np.zeros(len(boot_idxs), dtype=np.float64)
    for b, bidx in enumerate(boot_idxs):
        bp1 = p1_mp[:, bidx].mean(axis=1)
        b_sco = sc_orig_mp[:, bidx].mean(axis=1)
        b_sce = sc_ed_mp[:, bidx].mean(axis=1)
        b_plo = pl_orig_mp[:, bidx].mean(axis=1)
        b_ple = pl_ed_mp[:, bidx].mean(axis=1)
        boot_dtau_sc[b] = float(
            vectorized_kendall_tau_b(b_sce, bp1)[0] - vectorized_kendall_tau_b(b_sco, bp1)[0]
        )
        boot_dtau_pl[b] = float(
            vectorized_kendall_tau_b(b_ple, bp1)[0] - vectorized_kendall_tau_b(b_plo, bp1)[0]
        )
        boot_max_dsc[b] = float(np.max(np.abs(b_sce - b_sco)))
        boot_max_dpl[b] = float(np.max(np.abs(b_ple - b_plo)))

    max_abs_sc_shift = float(np.max(np.abs(sc_ed_m - sc_orig_m)))
    abs_tau_sc_shift = float(abs(tau_sc_ed - tau_sc_orig))
    max_abs_pl_shift = float(np.max(np.abs(pl_ed_m - pl_orig_m)))
    abs_tau_pl_shift = float(abs(tau_pl_ed - tau_pl_orig))

    per_model = {}
    for i, m in enumerate(mids):
        d_sc = sc_ed_mp[i] - sc_orig_mp[i]
        d_pl = pl_ed_mp[i] - pl_orig_mp[i]
        per_model[m] = {
            "sc_fr_orig": float(sc_orig_m[i]),
            "sc_fr_edited": float(sc_ed_m[i]),
            "sc_fr_edited_minus_orig": float(sc_ed_m[i] - sc_orig_m[i]),
            "sc_fr_shift_boot_ci95": ci95([d_sc[bidx].mean() for bidx in boot_idxs]),
            "sc_fr_odd_edited": float(sc_odd_m[i]),
            "sc_fr_odd_minus_orig": float(sc_odd_m[i] - sc_orig_m[i]),
            "sc_plain_orig": float(pl_orig_m[i]),
            "sc_plain_edited": float(pl_ed_m[i]),
            "sc_plain_edited_minus_orig": float(pl_ed_m[i] - pl_orig_m[i]),
            "sc_plain_shift_boot_ci95": ci95([d_pl[bidx].mean() for bidx in boot_idxs]),
        }

    passes = bool(max_abs_sc_shift < 0.01 and abs_tau_sc_shift < 0.02)
    plain_fails_as_expected = bool(max_abs_pl_shift >= 0.01 or abs_tau_pl_shift >= 0.02)
    return {
        "seed": int(seed),
        "new_keys_computed": int(new_k),
        "math_verify": {
            "max_abs_sc_shift": max_abs_sc_shift,
            "boot_ci95_max_abs_sc_shift": ci95(boot_max_dsc),
            "tau_orig_vs_p1": tau_sc_orig,
            "tau_edited_vs_p1": tau_sc_ed,
            "tau_edited_minus_orig": float(tau_sc_ed - tau_sc_orig),
            "boot_ci95_tau_shift": ci95(boot_dtau_sc),
            "odd_sample_sensitivity_max_abs_sc_shift": float(np.max(np.abs(sc_odd_m - sc_orig_m))),
            "odd_sample_sensitivity_tau_edited_minus_orig": float(tau_sc_odd - tau_sc_orig),
        },
        "plain_exact": {
            "max_abs_sc_shift": max_abs_pl_shift,
            "boot_ci95_max_abs_sc_shift": ci95(boot_max_dpl),
            "tau_orig_vs_p1": tau_pl_orig,
            "tau_edited_vs_p1": tau_pl_ed,
            "tau_edited_minus_orig": float(tau_pl_ed - tau_pl_orig),
            "boot_ci95_tau_shift": ci95(boot_dtau_pl),
            "fails_invariance_as_expected": plain_fails_as_expected,
        },
        "per_model": per_model,
        "pass_rule": "max_m |SC_fr_edited(m) minus SC_fr_orig(m)| < 0.01 AND |tau_edited minus tau_orig| < 0.02",
        "passes": passes,
    }


def eval_s4_bug_detection(
    pids: list[str],
    golds: list[str],
    ans_mpn: list[list[list[str | None]]],
    orig_ids_mpn: np.ndarray,
    corr_mpn: np.ndarray,
    boot_idxs: np.ndarray,
    mids: list[str],
    kc: dict[str, str],
    gc: dict[str, int],
    r_grid: tuple[float, ...] = R_GRID_S4,
    workers: int = 6,
    seed: int = SEED_S4,
) -> dict[str, Any]:
    """S4: Single-model cross-problem extraction bug at r in {0.10, 0.25, 0.50}."""
    a03, _, _ = load_upstream_modules()
    m_cnt, p_cnt, n = orig_ids_mpn.shape
    assert p_cnt >= 2, "S4 cross-problem bug injection requires at least 2 problems"
    rng = np.random.default_rng(seed)
    rates = sorted(float(r) for r in r_grid)
    max_r = max(rates)
    total_slots = p_cnt * n

    # Pre-draw nested slot order and donor answers for each model up to max_r
    donor_plan: dict[int, tuple[np.ndarray, dict[int, str]]] = {}
    need_keys: list[tuple[str, str]] = []
    need_golds: list[tuple[str, str, str]] = []

    for mi in range(m_cnt):
        valid_by_p = [[a for a in ans_mpn[mi][pi] if a is not None] for pi in range(p_cnt)]
        non_empty_ps = [pi for pi in range(p_cnt) if valid_by_p[pi]]
        perm = rng.permutation(total_slots)
        k_max = int(round(max_r * total_slots))
        slot_donors: dict[int, str] = {}
        for flat_idx in perm[:k_max]:
            pi = int(flat_idx // n)
            cand_ps = [q for q in non_empty_ps if q != pi]
            if cand_ps:
                q = int(cand_ps[int(rng.integers(0, len(cand_ps)))])
                donor_ans = valid_by_p[q][int(rng.integers(0, len(valid_by_p[q])))]
            else:
                donor_ans = "__unmatched_synthetic_bug__"
            slot_donors[int(flat_idx)] = donor_ans
            need_keys.append(("norm", donor_ans))
            need_golds.append((pids[pi], golds[pi], donor_ans))
        donor_plan[mi] = (perm, slot_donors)

    new_k, new_g = batch_fill_caches(kc, gc, need_keys, need_golds, workers=workers)

    sc0_mp = vectorized_problem_sc(orig_ids_mpn)
    p10_mp = corr_mpn.mean(axis=2)
    sc0_m = sc0_mp.mean(axis=1)
    p10_m = p10_mp.mean(axis=1)

    # Baseline problem-cluster bootstrap 95% intervals [L_0(m), U_0(m)]
    sc0_boot = np.stack([sc0_mp[:, bidx].mean(axis=1) for bidx in boot_idxs], axis=0)  # (B, M)
    p10_boot = np.stack([p10_mp[:, bidx].mean(axis=1) for bidx in boot_idxs], axis=0)  # (B, M)
    sc0_ci = {mids[i]: ci95(sc0_boot[:, i]) for i in range(m_cnt)}
    p10_ci = {mids[i]: ci95(p10_boot[:, i]) for i in range(m_cnt)}

    per_model: dict[str, Any] = {}
    min_r_sc_list: list[float | None] = []
    min_r_p1_list: list[float | None] = []
    all_sc_monotone = True
    all_p1_monotone = True

    for mi, m in enumerate(mids):
        perm, slot_donors = donor_plan[mi]
        sc_series = [float(sc0_m[mi])]
        p1_series = [float(p10_m[mi])]
        by_r: dict[str, Any] = {}

        for r in rates:
            k_slots = int(round(r * total_slots))
            chosen = set(int(x) for x in perm[:k_slots])
            sc_r_p = np.zeros(p_cnt, dtype=np.float64)
            p1_r_p = np.zeros(p_cnt, dtype=np.float64)
            for pi in range(p_cnt):
                row_keys: list[str | None] = []
                row_corr = np.zeros(n, dtype=np.float64)
                base_flat = pi * n
                for si in range(n):
                    flat = base_flat + si
                    a = slot_donors[flat] if flat in chosen else ans_mpn[mi][pi][si]
                    if a is None:
                        row_keys.append(None)
                        row_corr[si] = 0.0
                    else:
                        row_keys.append(kc[f"norm\x00{a}"])
                        row_corr[si] = float(gc[f"{pids[pi]}\x00{a}"])
                ids_row = a03.clusters(row_keys)
                sc_r_p[pi] = a03.problem_sc(ids_row)
                p1_r_p[pi] = float(row_corr.mean())

            sc_r = float(sc_r_p.mean())
            p1_r = float(p1_r_p.mean())
            sc_series.append(sc_r)
            p1_series.append(p1_r)

            sc_drop = float(sc0_m[mi] - sc_r)
            p1_drop = float(p10_m[mi] - p1_r)
            sc_detected = bool(sc_r < sc0_ci[m][0])
            p1_detected = bool(p1_r < p10_ci[m][0])

            # Single-model corrupted 10-model vector vs clean pass@1_fr and vs corrupted pass@1_fr
            sc_vec = sc0_m.copy()
            sc_vec[mi] = sc_r
            p1_vec = p10_m.copy()
            p1_vec[mi] = p1_r
            tau_vs_clean_p1 = float(vectorized_kendall_tau_b(sc_vec, p10_m)[0])
            tau_vs_corrupted_p1 = float(vectorized_kendall_tau_b(sc_vec, p1_vec)[0])

            d_sc_p = sc0_mp[mi] - sc_r_p
            d_p1_p = p10_mp[mi] - p1_r_p
            by_r[f"{r:.2f}"] = {
                "r": r,
                "corrupted_slots": k_slots,
                "sc_fr": sc_r,
                "sc_fr_clean_minus_bug": sc_drop,
                "sc_fr_drop_paired_boot_ci95": ci95([d_sc_p[bidx].mean() for bidx in boot_idxs]),
                "sc_fr_detected_outside_95ci": sc_detected,
                "p1_fr": p1_r,
                "p1_fr_clean_minus_bug": p1_drop,
                "p1_fr_drop_paired_boot_ci95": ci95([d_p1_p[bidx].mean() for bidx in boot_idxs]),
                "p1_fr_detected_outside_95ci": p1_detected,
                "tau_sc_vs_clean_p1": tau_vs_clean_p1,
                "tau_sc_vs_corrupted_p1": tau_vs_corrupted_p1,
            }

        sc_mono = all(sc_series[i] > sc_series[i + 1] for i in range(len(sc_series) - 1))
        p1_mono = all(p1_series[i] > p1_series[i + 1] for i in range(len(p1_series) - 1))
        all_sc_monotone = all_sc_monotone and sc_mono
        all_p1_monotone = all_p1_monotone and p1_mono

        det_sc = [r for r in rates if by_r[f"{r:.2f}"]["sc_fr_detected_outside_95ci"]]
        det_p1 = [r for r in rates if by_r[f"{r:.2f}"]["p1_fr_detected_outside_95ci"]]
        min_r_sc = float(min(det_sc)) if det_sc else None
        min_r_p1 = float(min(det_p1)) if det_p1 else None
        min_r_sc_list.append(min_r_sc)
        min_r_p1_list.append(min_r_p1)

        per_model[m] = {
            "sc_fr_clean": float(sc0_m[mi]),
            "sc_fr_clean_boot_ci95": sc0_ci[m],
            "sc_fr_lower_halfwidth_95": float(sc0_m[mi] - sc0_ci[m][0]),
            "p1_fr_clean": float(p10_m[mi]),
            "p1_fr_clean_boot_ci95": p10_ci[m],
            "p1_fr_lower_halfwidth_95": float(p10_m[mi] - p10_ci[m][0]),
            "sc_monotone_decreasing": bool(sc_mono),
            "p1_monotone_decreasing": bool(p1_mono),
            "smallest_detected_r_sc_fr": min_r_sc,
            "smallest_detected_r_p1_fr": min_r_p1,
            "by_r": by_r,
        }

    every_model_le_025 = all(r is not None and r <= 0.25 for r in min_r_sc_list)
    mean_min_r_sc = float(np.mean([r for r in min_r_sc_list if r is not None])) if all(r is not None for r in min_r_sc_list) else None
    mean_min_r_p1 = float(np.mean([r for r in min_r_p1_list if r is not None])) if all(r is not None for r in min_r_p1_list) else None

    passes = bool(all_sc_monotone and every_model_le_025)
    return {
        "r_grid": rates,
        "seed": int(seed),
        "new_keys_computed": int(new_k),
        "new_golds_computed": int(new_g),
        "all_models_sc_monotone": bool(all_sc_monotone),
        "all_models_p1_monotone": bool(all_p1_monotone),
        "every_model_sc_detected_at_r_le_025": bool(every_model_le_025),
        "mean_smallest_detected_r_sc_fr": mean_min_r_sc,
        "mean_smallest_detected_r_p1_fr": mean_min_r_p1,
        "num_models_detected_sc_fr": int(sum(r is not None for r in min_r_sc_list)),
        "num_models_detected_p1_fr": int(sum(r is not None for r in min_r_p1_list)),
        "per_model": per_model,
        "pass_rule": "SC_fr strictly decreases in r for all models AND smallest_detected_r_sc_fr <= 0.25 for every model",
        "passes": passes,
    }


def _compute_xsc_per_problem(global_key_ids_mpn: np.ndarray) -> np.ndarray:
    """Compute XSC(m, p) in {0, 1} from global per-problem key IDs (shape M x P x n; -1 = None)."""
    m_cnt, p_cnt, n = global_key_ids_mpn.shape
    plur_mp = np.full((m_cnt, p_cnt), -1, dtype=int)
    for mi in range(m_cnt):
        for pi in range(p_cnt):
            row = global_key_ids_mpn[mi, pi]
            v = row[row >= 0]
            if len(v):
                # Tie-break by first occurrence in row order
                seen_order: list[int] = []
                counts: dict[int, int] = {}
                for val in v.tolist():
                    if val not in counts:
                        seen_order.append(val)
                        counts[val] = 0
                    counts[val] += 1
                plur_mp[mi, pi] = max(seen_order, key=lambda k: counts[k])

    xsc_mp = np.zeros((m_cnt, p_cnt), dtype=np.float64)
    if m_cnt < 2:
        return xsc_mp
    for mi in range(m_cnt):
        for pi in range(p_cnt):
            own = plur_mp[mi, pi]
            if own < 0:
                continue
            seen_order = []
            counts = {}
            for mj in range(m_cnt):
                if mj == mi:
                    continue
                for val in global_key_ids_mpn[mj, pi].tolist():
                    if val >= 0:
                        if val not in counts:
                            seen_order.append(val)
                            counts[val] = 0
                        counts[val] += 1
            if counts:
                pool_plur = max(seen_order, key=lambda k: counts[k])
                if own == pool_plur:
                    xsc_mp[mi, pi] = 1.0
    return xsc_mp


def eval_s5_diversity_collapse(
    keys_mpn: list[list[list[str | None]]],
    orig_ids_mpn: np.ndarray,
    corr_mpn: np.ndarray,
    p1_full_m: np.ndarray,
    boot_idxs: np.ndarray,
    mids: list[str],
    c_grid: tuple[float, ...] = C_GRID_S5,
    seed: int = SEED_S5,
) -> dict[str, Any]:
    """S5: Single-model diversity collapse c in {0.25, 0.50, 0.75, 1.00} + exploratory XSC."""
    m_cnt, p_cnt, n = orig_ids_mpn.shape
    rng = np.random.default_rng(seed)
    fracs = sorted(float(c) for c in c_grid)

    # Encode canonical keys on each problem into problem-shared integer IDs (0..K_p-1, -1 for None)
    gids_mpn = np.full((m_cnt, p_cnt, n), -1, dtype=int)
    for pi in range(p_cnt):
        vocab: dict[str, int] = {}
        for mi in range(m_cnt):
            for si in range(n):
                k = keys_mpn[mi][pi][si]
                if k is not None:
                    gids_mpn[mi, pi, si] = vocab.setdefault(k, len(vocab))

    sc0_mp = vectorized_problem_sc(orig_ids_mpn)
    sc0_m = sc0_mp.mean(axis=1)
    xsc0_mp = _compute_xsc_per_problem(gids_mpn)
    xsc0_m = xsc0_mp.mean(axis=1)
    p1_mp = corr_mpn.mean(axis=2)

    tau_sc_clean = float(vectorized_kendall_tau_b(sc0_m, p1_full_m)[0])
    tau_xsc_clean = float(vectorized_kendall_tau_b(xsc0_m, p1_full_m)[0])
    boot_tau_xsc_clean = [
        float(vectorized_kendall_tau_b(xsc0_mp[:, bidx].mean(axis=1), p1_mp[:, bidx].mean(axis=1))[0])
        for bidx in boot_idxs
    ]

    # Pre-draw random slot permutations of {1, ..., n-1} for each (m, p)
    tail = np.broadcast_to(np.arange(1, n), (m_cnt, p_cnt, max(0, n - 1)))
    tail_perms = rng.permuted(tail, axis=2) if n > 1 else np.zeros((m_cnt, p_cnt, 0), dtype=int)

    by_c: dict[str, Any] = {}
    weakest_idx = int(np.argmin(p1_full_m))
    weakest_mid = mids[weakest_idx]

    for c in fracs:
        n_copies = max(1, int(round(c * n)))
        n_overwrite = min(max(0, n - 1), n_copies - 1)

        sc_taus_m: list[float] = []
        xsc_taus_m: list[float] = []
        sc_shifts_m: list[float] = []
        xsc_shifts_m: list[float] = []
        per_collapsed_model: dict[str, Any] = {}

        # Store per-problem arrays for bootstrap of min_m tau at c=1.0 (and all c)
        sc_collapsed_mp_by_m = np.zeros((m_cnt, m_cnt, p_cnt), dtype=np.float64)
        xsc_collapsed_mp_by_m = np.zeros((m_cnt, m_cnt, p_cnt), dtype=np.float64)

        for m_star in range(m_cnt):
            g_mod = gids_mpn.copy()
            if n_overwrite > 0:
                slots = tail_perms[m_star, :, :n_overwrite]  # (P, n_overwrite)
                p_idx = np.arange(p_cnt)[:, None]
                g_mod[m_star, p_idx, slots] = g_mod[m_star, :, 0:1]

            sc_star_p = vectorized_problem_sc(g_mod[m_star])  # (P,)
            sc_all_mp = sc0_mp.copy()
            sc_all_mp[m_star] = sc_star_p
            xsc_all_mp = _compute_xsc_per_problem(g_mod)

            sc_collapsed_mp_by_m[m_star] = sc_all_mp
            xsc_collapsed_mp_by_m[m_star] = xsc_all_mp

            sc_vec = sc_all_mp.mean(axis=1)
            xsc_vec = xsc_all_mp.mean(axis=1)
            t_sc = float(vectorized_kendall_tau_b(sc_vec, p1_full_m)[0])
            t_xsc = float(vectorized_kendall_tau_b(xsc_vec, p1_full_m)[0])

            # 1-indexed rank (1 = highest score)
            sc_rank = int(1 + np.sum(sc_vec > sc_vec[m_star]))
            xsc_rank = int(1 + np.sum(xsc_vec > xsc_vec[m_star]))

            sc_shift = float(sc_vec[m_star] - sc0_m[m_star])
            xsc_shift = float(xsc_vec[m_star] - xsc0_m[m_star])
            sc_taus_m.append(t_sc)
            xsc_taus_m.append(t_xsc)
            sc_shifts_m.append(sc_shift)
            xsc_shifts_m.append(xsc_shift)

            per_collapsed_model[mids[m_star]] = {
                "sc_fr_collapsed": float(sc_vec[m_star]),
                "sc_fr_collapsed_minus_clean": sc_shift,
                "sc_fr_rank_of_M": sc_rank,
                "tau_sc_fr_vs_p1": t_sc,
                "xsc_collapsed": float(xsc_vec[m_star]),
                "xsc_collapsed_minus_clean": xsc_shift,
                "xsc_rank_of_M": xsc_rank,
                "tau_xsc_vs_p1": t_xsc,
            }

        boot_min_tau_sc = np.zeros(len(boot_idxs), dtype=np.float64)
        boot_min_tau_xsc = np.zeros(len(boot_idxs), dtype=np.float64)
        for b, bidx in enumerate(boot_idxs):
            bp1 = p1_mp[:, bidx].mean(axis=1)
            bsc = sc_collapsed_mp_by_m[:, :, bidx].mean(axis=2)  # (M_star, M)
            bxsc = xsc_collapsed_mp_by_m[:, :, bidx].mean(axis=2)
            boot_min_tau_sc[b] = float(np.min(vectorized_kendall_tau_b(bsc, bp1[None, :])))
            boot_min_tau_xsc[b] = float(np.min(vectorized_kendall_tau_b(bxsc, bp1[None, :])))

        by_c[f"{c:.2f}"] = {
            "c": c,
            "n_copies_of_sample0": n_copies,
            "min_tau_sc_fr_vs_p1": float(np.min(sc_taus_m)),
            "median_tau_sc_fr_vs_p1": float(np.median(sc_taus_m)),
            "boot_ci95_min_tau_sc_fr": ci95(boot_min_tau_sc),
            "max_abs_sc_fr_shift": float(np.max(np.abs(sc_shifts_m))),
            "mean_sc_fr_shift": float(np.mean(sc_shifts_m)),
            "weakest_model_sc_fr_shift": float(per_collapsed_model[weakest_mid]["sc_fr_collapsed_minus_clean"]),
            "weakest_model_sc_fr_rank": int(per_collapsed_model[weakest_mid]["sc_fr_rank_of_M"]),
            "min_tau_xsc_vs_p1": float(np.min(xsc_taus_m)),
            "median_tau_xsc_vs_p1": float(np.median(xsc_taus_m)),
            "boot_ci95_min_tau_xsc": ci95(boot_min_tau_xsc),
            "max_abs_xsc_shift": float(np.max(np.abs(xsc_shifts_m))),
            "mean_xsc_shift": float(np.mean(xsc_shifts_m)),
            "weakest_model_xsc_shift": float(per_collapsed_model[weakest_mid]["xsc_collapsed_minus_clean"]),
            "weakest_model_xsc_rank": int(per_collapsed_model[weakest_mid]["xsc_rank_of_M"]),
            "per_collapsed_model": per_collapsed_model,
        }

    full_key = f"{max(fracs):.2f}"
    full = by_c[full_key]
    sc_passes = bool(full["min_tau_sc_fr_vs_p1"] >= 0.80 and full["max_abs_sc_fr_shift"] < 0.05)
    xsc_strict_passes = bool(
        tau_xsc_clean >= 0.80 and full["min_tau_xsc_vs_p1"] >= 0.80 and full["max_abs_xsc_shift"] < 0.05
    )
    xsc_ranking_survives = bool(
        tau_xsc_clean >= 0.80
        and full["min_tau_xsc_vs_p1"] >= 0.80
        and full["weakest_model_xsc_rank"] == m_cnt
    )

    return {
        "c_grid": fracs,
        "seed": int(seed),
        "weakest_model_by_p1": weakest_mid,
        "clean_baseline": {
            "tau_sc_fr_vs_p1": tau_sc_clean,
            "tau_xsc_vs_p1": tau_xsc_clean,
            "boot_ci95_tau_xsc_vs_p1": ci95(boot_tau_xsc_clean),
            "xsc_per_model": {mids[i]: float(xsc0_m[i]) for i in range(m_cnt)},
        },
        "by_c": by_c,
        "pass_rule": "At c=1.00: min_{m*} tau(Metric, pass@1_fr) >= 0.80 AND max_{m*} |Metric_collapsed minus Metric_clean| < 0.05",
        "passes": sc_passes,
        "sc_fr_fails_as_predicted": bool(not sc_passes),
        "exploratory_xsc": {
            "labelled_exploratory": True,
            "excluded_from_frozen_verdict": True,
            "clean_ranks_like_p1_tau_ge_080": bool(tau_xsc_clean >= 0.80),
            "ranking_survives_full_collapse": xsc_ranking_survives,
            "passes_strict_shift_and_tau_rule": xsc_strict_passes,
        },
    }


def eval_s6_confident_wrongness(
    orig_ids_mpn: np.ndarray,
    corr_mpn: np.ndarray,
    boot_idxs: np.ndarray,
    mids: list[str],
    threshold: float = 0.75,
) -> dict[str, Any]:
    """S6 (diagnostic, no pass/fail): confident wrongness at SCP_fr >= 0.75 and SC_fr minus pass@1_fr."""
    a03, _, _ = load_upstream_modules()
    m_cnt, p_cnt, _ = orig_ids_mpn.shape

    sc_mp = vectorized_problem_sc(orig_ids_mpn)
    p1_mp = corr_mpn.mean(axis=2)
    scp_mp = np.zeros((m_cnt, p_cnt), dtype=np.float64)
    plur_corr_mp = np.zeros((m_cnt, p_cnt), dtype=np.float64)

    for mi in range(m_cnt):
        for pi in range(p_cnt):
            ids = orig_ids_mpn[mi, pi]
            scp_mp[mi, pi] = a03.scp(ids)
            plur_corr_mp[mi, pi] = a03.plurality_correct(ids, corr_mpn[mi, pi])

    conf_mp = (scp_mp >= threshold).astype(np.float64)
    conf_wrong_mp = ((scp_mp >= threshold) & (plur_corr_mp == 0.0)).astype(np.float64)
    gap_mp = sc_mp - p1_mp  # exact subtraction order: SC_fr minus pass@1_fr

    p1_m = p1_mp.mean(axis=1)
    sc_m = sc_mp.mean(axis=1)
    gap_m = gap_mp.mean(axis=1)
    cw_m = conf_wrong_mp.mean(axis=1)

    per_model: dict[str, Any] = {}
    for i, m in enumerate(mids):
        n_conf = int(conf_mp[i].sum())
        n_cw = int(conf_wrong_mp[i].sum())
        cond_wrong = float(n_cw / n_conf) if n_conf > 0 else None
        per_model[m] = {
            "denominator_problems": int(p_cnt),
            "p1_fr": float(p1_m[i]),
            "sc_fr": float(sc_m[i]),
            "sc_fr_minus_p1_fr": float(gap_m[i]),
            "boot_ci95_sc_minus_p1": ci95([gap_mp[i, bidx].mean() for bidx in boot_idxs]),
            "n_confident_scp_ge_075": n_conf,
            "confident_share_p500": float(conf_mp[i].mean()),
            "n_confident_wrong": n_cw,
            "confident_wrong_share_p500": float(cw_m[i]),
            "boot_ci95_confident_wrong_share_p500": ci95([conf_wrong_mp[i, bidx].mean() for bidx in boot_idxs]),
            "conditional_wrong_rate_given_confident_var_denom": cond_wrong,
            "binomial_dispersion_ref_minus_p_1_minus_p": float(-p1_m[i] * (1.0 - p1_m[i])),
        }

    if m_cnt >= 3 and np.std(p1_m) > 0 and np.std(gap_m) > 0:
        sp_rho = float(spearmanr(p1_m, gap_m)[0])
        pr_r = float(pearsonr(p1_m, gap_m)[0])
        slope = float(np.polyfit(p1_m, gap_m, 1)[0])
    else:
        sp_rho, pr_r, slope = 0.0, 0.0, 0.0
    kt_tau = float(vectorized_kendall_tau_b(p1_m, gap_m)[0])

    boot_rho, boot_slope = [], []
    for bidx in boot_idxs:
        bp1 = p1_mp[:, bidx].mean(axis=1)
        bgap = gap_mp[:, bidx].mean(axis=1)
        if m_cnt >= 3 and np.std(bp1) > 0 and np.std(bgap) > 0:
            r_val = float(spearmanr(bp1, bgap)[0])
            boot_rho.append(r_val if r_val == r_val else 0.0)
            boot_slope.append(float(np.polyfit(bp1, bgap, 1)[0]))
        else:
            boot_rho.append(0.0)
            boot_slope.append(0.0)

    return {
        "diagnostic_only": True,
        "threshold_scp": float(threshold),
        "denominator_problems_fixed": int(p_cnt),
        "strength_dependence_gap_vs_p1_fr": {
            "spearman_rho": sp_rho,
            "boot_ci95_spearman_rho": ci95(boot_rho),
            "kendall_tau": kt_tau,
            "pearson_r": pr_r,
            "ols_slope_gap_on_p1_fr": slope,
            "boot_ci95_ols_slope": ci95(boot_slope),
        },
        "per_model": per_model,
    }
