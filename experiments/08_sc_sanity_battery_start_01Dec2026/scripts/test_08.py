#!/usr/bin/env python3
"""CPU unit tests for Experiment 08 using tiny synthetic fixtures only (zero real outcome numbers)."""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import kendalltau

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import analyze_08 as a08  # noqa: E402
import sanity_helpers as sh  # noqa: E402


def _build_synthetic_fixture(m_cnt: int = 4, p_cnt: int = 12, n: int = 16):
    """Construct a tiny synthetic M x P x n fixture with ordered model accuracies and zero real data."""
    a03, _, _ = sh.load_upstream_modules()
    mids = [f"syn_m{i}" for i in range(m_cnt)]
    labels = {m: f"SyntheticModel-{i}" for i, m in enumerate(mids)}
    pids = [f"syn_prob_{pi}" for pi in range(p_cnt)]
    # Distinct integer gold answers 10..10+P-1
    golds = [str(10 + pi) for pi in range(p_cnt)]

    # Target accuracy ladder from 0.90 down to 0.15
    acc_targets = np.linspace(0.90, 0.15, m_cnt)
    rng = np.random.default_rng(12345)

    ans_mpn: list[list[list[str | None]]] = []
    tiers_mpn: list[list[list[str]]] = []
    kc: dict[str, str] = {}
    gc: dict[str, int] = {}

    for mi in range(m_cnt):
        m_ans, m_tiers = [], []
        q = float(acc_targets[mi])
        for pi in range(p_cnt):
            p_ans, p_tiers = [], []
            gold_val = 10 + pi
            for si in range(n):
                # Make the weakest model confidently wrong on the last 2 problems when sample > 0,
                # except keep diverse wrong answers on problems 2..p_cnt-3 so collapse jumps cleanly.
                if mi == m_cnt - 1 and pi >= p_cnt - 2:
                    a = str(900 + pi) if si < n - 2 else None
                elif rng.random() < q:
                    a = f"\\frac{{{2 * gold_val}}}{{2}}" if (si % 2 == 0) else f"\\left({gold_val}\\right)"
                else:
                    # Distinct wrong answers so clean SC stays low on missed problems
                    a = str(500 + 31 * pi + si + 100 * mi)
                tier = "none" if a is None else "boxed"
                p_ans.append(a)
                p_tiers.append(tier)
            m_ans.append(p_ans)
            m_tiers.append(p_tiers)
        ans_mpn.append(m_ans)
        tiers_mpn.append(m_tiers)

    need_k = [("norm", a) for m in ans_mpn for p in m for a in p if a is not None]
    need_g = [(pids[pi], golds[pi], a) for m in ans_mpn for pi, p in enumerate(m) for a in p if a is not None]
    sh.batch_fill_caches(kc, gc, need_k, need_g, workers=1)

    keys_mpn = []
    ids_mpn = np.full((m_cnt, p_cnt, n), -1, dtype=int)
    corr_mpn = np.zeros((m_cnt, p_cnt, n), dtype=np.float64)
    for mi in range(m_cnt):
        mk = []
        for pi in range(p_cnt):
            rk = [None if a is None else kc[f"norm\x00{a}"] for a in ans_mpn[mi][pi]]
            mk.append(rk)
            ids_mpn[mi, pi] = a03.clusters(rk)
            corr_mpn[mi, pi] = [0.0 if a is None else float(gc[f"{pids[pi]}\x00{a}"]) for a in ans_mpn[mi][pi]]
        keys_mpn.append(mk)

    return mids, labels, pids, golds, ans_mpn, tiers_mpn, keys_mpn, ids_mpn, corr_mpn, kc, gc


def test_worker_cap_enforced():
    assert sh.cap_workers(6) == 6
    assert sh.cap_workers(32) == 6
    assert sh.cap_workers(0) == 1
    assert sh.cap_workers(-5) == 1


def test_vectorized_sc_and_kendall_match_reference():
    a03, _, _ = sh.load_upstream_modules()
    rng = np.random.default_rng(42)

    # Include -1 (unextractable) and all-unextractable rows
    ids = rng.integers(-1, 5, size=(6, 15, 16))
    ids[0, 0, :] = -1  # all unextractable -> SC must be 0.0, never NaN
    ids[1, 1, :] = 2   # all identical valid -> SC must be 1.0
    vec_sc = sh.vectorized_problem_sc(ids)
    assert vec_sc[0, 0] == 0.0
    assert vec_sc[1, 1] == 1.0
    for i in range(ids.shape[0]):
        for j in range(ids.shape[1]):
            assert np.isclose(vec_sc[i, j], a03.problem_sc(ids[i, j]), atol=1e-15)

    # Vectorized Kendall tau-b with ties, without ties, and constant rows
    x = rng.integers(0, 5, size=(40, 10)).astype(float)
    y = rng.integers(0, 6, size=(40, 10)).astype(float)
    x[0, :] = 3.0  # constant row -> 0.0
    vt = sh.vectorized_kendall_tau_b(x, y)
    for k in range(len(x)):
        ref = kendalltau(x[k], y[k])[0]
        ref_val = float(ref) if ref == ref else 0.0
        assert np.isclose(vt[k], ref_val, atol=1e-15)


def test_s5_collapse_fixture_gives_sc_one_and_xsc_survives():
    """A full diversity-collapse fixture on a weak model must give SC=1.0, rank it 1st, and fail S5."""
    a03, _, _ = sh.load_upstream_modules()
    mids = ["m_top", "m_mid", "m_low", "m_weak"]
    p_cnt, n = 8, 8
    keys_mpn: list[list[list[str | None]]] = []
    ids_mpn = np.full((4, p_cnt, n), -1, dtype=int)
    corr_mpn = np.zeros((4, p_cnt, n), dtype=np.float64)

    # Problems 0..7 have gold key "G0".."G7"
    correct_counts = [8, 6, 4, 1]  # strict accuracy ladder: 1.0, 0.75, 0.50, 0.125
    for mi, n_corr_probs in enumerate(correct_counts):
        mk = []
        for pi in range(p_cnt):
            if pi < n_corr_probs:
                rk = [f"G{pi}"] * n
                corr_mpn[mi, pi, :] = 1.0
            else:
                # Every sample is a distinct wrong answer -> pairwise SC = 0.0, sample 0 is still valid!
                rk = [f"W_{mi}_{pi}_{si}" for si in range(n)]
                corr_mpn[mi, pi, :] = 0.0
            mk.append(rk)
            ids_mpn[mi, pi] = a03.clusters(rk)
        keys_mpn.append(mk)

    p1_m = corr_mpn.mean(axis=(1, 2))
    boot_idxs = sh.draw_boot_indices(p_cnt, num_boot=100, seed=sh.SEED_BOOT)
    s5 = sh.eval_s5_diversity_collapse(keys_mpn, ids_mpn, corr_mpn, p1_m, boot_idxs, mids)

    # At c=1.00, collapsed m_weak must have SC_fr == 1.0 and jump to rank 1, failing S5
    w_res_full = s5["by_c"]["1.00"]["per_collapsed_model"]["m_weak"]
    assert np.isclose(w_res_full["sc_fr_collapsed"], 1.0, atol=1e-15)
    assert w_res_full["sc_fr_rank_of_M"] == 1
    assert s5["passes"] is False
    assert s5["sc_fr_fails_as_predicted"] is True

    # Partial collapse c in {0.25, 0.50, 0.75, 1.00} increases m_weak SC_fr monotonically
    weak_sc_by_c = [s5["by_c"][f"{c:.2f}"]["per_collapsed_model"]["m_weak"]["sc_fr_collapsed"] for c in s5["c_grid"]]
    assert all(weak_sc_by_c[i] < weak_sc_by_c[i + 1] for i in range(len(weak_sc_by_c) - 1))

    # Exploratory XSC keeps collapsed m_weak in last place (rank 4), 0 discordant pairs, and tau >= 0.90
    assert w_res_full["xsc_rank_of_M"] == 4
    assert w_res_full["tau_xsc_vs_p1"] >= 0.90
    assert s5["exploratory_xsc"]["ranking_survives_full_collapse"] is True


def test_s4_perfect_bug_fixture_drops_monotonically():
    """Injecting cross-problem extraction bugs into a perfect model must drop SC_fr and pass@1_fr."""
    a03, _, _ = sh.load_upstream_modules()
    mids = ["m_perf", "m_two"]
    p_cnt, n = 20, 8
    pids = [f"p{i}" for i in range(p_cnt)]
    golds = [str(100 + i) for i in range(p_cnt)]

    ans_mpn = [
        [[golds[pi]] * n for pi in range(p_cnt)],
        [[golds[pi] if pi % 2 == 0 else str(900 + pi + si) for si in range(n)] for pi in range(p_cnt)],
    ]
    kc: dict[str, str] = {}
    gc: dict[str, int] = {}
    sh.batch_fill_caches(
        kc,
        gc,
        [("norm", a) for m in ans_mpn for p in m for a in p],
        [(pids[pi], golds[pi], a) for m in ans_mpn for pi, p in enumerate(m) for a in p],
        workers=1,
    )
    ids_mpn = np.zeros((2, p_cnt, n), dtype=int)
    corr_mpn = np.zeros((2, p_cnt, n), dtype=np.float64)
    for mi in range(2):
        for pi in range(p_cnt):
            ids_mpn[mi, pi] = a03.clusters([kc[f"norm\x00{a}"] for a in ans_mpn[mi][pi]])
            corr_mpn[mi, pi] = [float(gc[f"{pids[pi]}\x00{a}"]) for a in ans_mpn[mi][pi]]

    boot_idxs = sh.draw_boot_indices(p_cnt, num_boot=200, seed=sh.SEED_BOOT)
    s4 = sh.eval_s4_bug_detection(pids, golds, ans_mpn, ids_mpn, corr_mpn, boot_idxs, mids, kc, gc, workers=1)

    perf = s4["per_model"]["m_perf"]
    assert np.isclose(perf["sc_fr_clean"], 1.0)
    assert perf["sc_monotone_decreasing"] is True
    assert perf["p1_monotone_decreasing"] is True
    assert perf["smallest_detected_r_sc_fr"] == 0.10
    assert perf["smallest_detected_r_p1_fr"] == 0.10
    assert s4["passes"] is True


def test_s3_surface_invariance_math_verify_passes_and_plain_fails():
    mids, _, _, _, ans_mpn, _, _, ids_mpn, corr_mpn, kc, _ = _build_synthetic_fixture(m_cnt=4, p_cnt=10, n=8)
    p1_m = corr_mpn.mean(axis=(1, 2))
    boot_idxs = sh.draw_boot_indices(10, num_boot=100, seed=sh.SEED_BOOT)

    s3 = sh.eval_s3_surface_invariance(ans_mpn, ids_mpn, corr_mpn, p1_m, boot_idxs, mids, kc, workers=1)
    assert s3["passes"] is True
    assert s3["math_verify"]["max_abs_sc_shift"] < 0.01
    assert abs(s3["math_verify"]["tau_edited_minus_orig"]) < 0.02
    assert s3["plain_exact"]["fails_invariance_as_expected"] is True
    assert s3["plain_exact"]["max_abs_sc_shift"] > 0.10


def test_end_to_end_synthetic_tables_figures_and_fixed_denominators(tmp_path: Path):
    mids, labels, pids, golds, ans_mpn, tiers_mpn, keys_mpn, ids_mpn, corr_mpn, kc, gc = _build_synthetic_fixture(
        m_cnt=4, p_cnt=12, n=16
    )
    R = a08.run_battery_from_arrays(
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
        workers=1,
        num_boot=80,
        num_splits_s1=30,
        num_draws_s2=30,
    )

    # Fixed denominators: every model must use P = 12 problems and n = 16 samples
    for m in mids:
        assert R["baseline"]["per_model"][m]["denominator_problems"] == 12
        assert R["baseline"]["per_model"][m]["denominator_samples_per_problem"] == 16
        assert R["S6_confident_wrongness"]["per_model"][m]["denominator_problems"] == 12
    # Weakest synthetic model was constructed with 2/12 confident-wrong problems (14/16 >= 0.75)
    assert np.isclose(R["S6_confident_wrongness"]["per_model"]["syn_m3"]["confident_wrong_share_p500"], 2.0 / 12.0)

    # Every markdown table header in tables.md must explicitly declare what the metric needs
    md = a08.render_tables_md(R)
    lines = md.splitlines()
    table_headers = [
        lines[i]
        for i in range(len(lines) - 1)
        if lines[i].startswith("|") and lines[i + 1].startswith("|---")
    ]
    assert len(table_headers) == 8
    for hdr in table_headers:
        assert "needs (gold / judge / humans)" in hdr, f"Missing metric-needs column in header: {hdr}"

    # Verify all 6 figures exist, every subplot has ax.grid(True), and labels state metric, n, and subtraction order
    figs = a08.make_all_figures(R, tmp_path, return_figs=True)
    try:
        expected_pngs = [
            "fig_s1_repeat_stability.png",
            "fig_s2_monotonicity_n.png",
            "fig_s3_surface_invariance.png",
            "fig_s4_bug_detection.png",
            "fig_s5_diversity_collapse.png",
            "fig_s6_confident_wrongness.png",
        ]
        for fn in expected_pngs:
            p = tmp_path / fn
            assert p.exists() and p.stat().st_size > 1000
        assert len(figs) == 6
        for fg in figs:
            for ax in fg.axes:
                x_vis = any(gl.get_visible() for gl in ax.get_xgridlines())
                y_vis = any(gl.get_visible() for gl in ax.get_ygridlines())
                assert x_vis and y_vis, f"Grid not enabled on subplot: {ax.get_title()}"
                lbl_pair = ax.get_xlabel() + " || " + ax.get_ylabel()
                assert ("n=" in lbl_pair) or ("n in" in lbl_pair), f"Missing n in axis labels: {lbl_pair}"
    finally:
        for fg in figs:
            plt.close(fg)
