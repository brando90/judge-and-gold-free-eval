#!/usr/bin/env python3
"""Experiment 06 analysis (CPU only, no model calls). Implements PREREG.md.

    python3 analyze_06.py select --gen06 <dir with math500__<hf>.jsonl pilot files> --out ../results
    python3 analyze_06.py run --gen06 <dir> --gsm05-gen <exp 05 gen dir> --gsm-tasks <tasks_gsm8k_test.jsonl> --out ../results

`select`: the Part B pilot (n = 2, MATH-500) -> results/selection.json (frozen rule in PREREG.md).
`run`: Part A (exp 05 re-score of the ten GSM8K models), Part B (13 models on GSM8K and MATH-500), Part C (thinking mode, subsets, n = 8).
Reuses exp 05's analysis helpers (rank_block, draw_indices, official grader), exp 04's extractor and exp 03's matcher.
Writes results/results.json, results/tables.md, results/bootstrap_seed.json, results/model_rank.png.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
REPO = EXP.parent.parent
sys.path.insert(0, str(REPO / "experiments/05_gsm8k_format_robust_sc/scripts"))
import analyze_gsm8k as a05  # noqa: E402
import generate_gsm8k as g05  # noqa: E402

BOOT, SEED, N = 2000, 20261130, 16
CANDIDATES = ["Qwen/Qwen3.5-9B", "Qwen/Qwen3-Coder-30B-A3B-Instruct", "Qwen/Qwen3.6-27B", "Qwen/Qwen3-14B",
              "Qwen/Qwen3.5-2B", "Qwen/Qwen3.5-0.8B"]
THINK = [("qwen3_4b_think", "Qwen3-4B (thinking)", "Qwen/Qwen3-4B", "qwen3_4b"),
         ("qwen3_8b_think", "Qwen3-8B (thinking)", "Qwen/Qwen3-8B", "qwen3_8b")]
SUBSET = {"math500": 200, "gsm8k": 300}
TEN = [(m[0], m[1], m[2]) for m in g05.MODELS]
MATH_TASKS = REPO / "experiments/tfa-vs-judge/runs/bon_math_tasks.jsonl"
EXP04 = REPO / "experiments/04_format_robust_sc_and_more_models/results"
KC_SEED, GC_SEED = EXP04 / "key_cache.json", EXP04 / "gold_cache.json"
MATH_DIRS = [REPO / "experiments/03_model_level_ranking_sc/results/gen", EXP04 / "gen",
             REPO / "experiments/tfa-vs-judge/runs/bon"]
A03 = a05.matcher()
FR = a05.fr_module()
_kc: dict = {}
_gc: dict = {}


def short(hf: str) -> str:
    return hf.split("/")[-1]


def label_of(hf: str) -> str:
    return short(hf) + " (non-thinking)" if hf.startswith("Qwen/Qwen3") and "Coder" not in hf else short(hf)


# --------------------------------------------------------------------- loading
def math_tasks():
    return [json.loads(l) for l in MATH_TASKS.read_text().splitlines() if l.strip()]


def find_math_file(hf: str):
    nm = f"bon_math__{hf.replace('/', '__')}.jsonl"
    for d in MATH_DIRS:
        if (d / nm).exists():
            return d / nm
    return None


def load(path, pids, n):
    if path is None or not Path(path).exists():
        return None, "no file"
    return a05.load_model_file(Path(path), pids, n)


def post_think(text: str, whole_if_missing: bool) -> str:
    if "</think>" in text:
        return text.rsplit("</think>", 1)[1]
    return text if whole_if_missing else ""


# --------------------------------------------------------------------- scoring
def seed_caches():
    if _kc or _gc:
        return
    if KC_SEED.exists():
        _kc.update(json.loads(KC_SEED.read_text()))
    if GC_SEED.exists():
        _gc.update(json.loads(GC_SEED.read_text()))


def key_of(ans):
    k = "norm\x00" + ans
    if k not in _kc:
        _kc[k] = A03.canon_key("norm", ans)
    return _kc[k]


def gold_hit(pid, gold, ans):
    k = f"{pid}\x00{ans}"
    if k not in _gc:
        _gc[k] = A03.gold_ok(gold, ans)
    return _gc[k]


def score_generic(pids, golds, by_model, n, official):
    """by_model[mid][problem][sample] = {text, finish}. -> per[mid][variant] = {sc, p1, official}, tiers, truncated."""
    seed_caches()
    P = len(pids)
    per, tiers, trunc = {}, {}, {}
    for mid, rows in by_model.items():
        assert len(rows) == P, (mid, len(rows), P)
        tr = []
        tc = {k: 0 for k in ("boxed", "phrase", "math", "number", "none")}
        per[mid] = {}
        for variant in ("fr", "fr_stop", "fr12"):
            sc, p1, off = np.zeros(P), np.zeros(P), np.zeros(P)
            for pi, samples in enumerate(rows):
                use = samples[:n]
                assert len(use) == n, (mid, pi, len(use))
                ex = [a05.apply_variant(s["text"], s.get("finish") or "stop", variant) for s in use]
                if variant == "fr":
                    tr += [1.0 if (s.get("finish") or "stop") == "length" else 0.0 for s in use]
                    for _a, t in ex:
                        tc[t] += 1
                keys = [None if a is None else key_of(a) for a, _t in ex]
                sc[pi] = A03.problem_sc(A03.clusters(keys))
                p1[pi] = float(np.mean([0 if a is None else gold_hit(pids[pi], golds[pi], a) for a, _t in ex]))
                if official:
                    off[pi] = float(np.mean([0 if a is None else a05.official_correct(golds[pi], a) for a, _t in ex]))
            per[mid][variant] = {"sc": sc, "p1": p1, "official": off}
        tot = sum(tc.values())
        tiers[mid] = {k: v / tot if tot else 0.0 for k, v in tc.items()}
        trunc[mid] = float(np.mean(tr))
    return per, tiers, trunc


def block(per, ids, idxs, variant="fr", target="p1", cand="sc", labels=None):
    c = np.stack([per[m][variant][cand] for m in ids])
    t = np.stack([per[m][variant][target] for m in ids])
    r = a05.rank_block(c, t, idxs, list(ids))
    return r


def close_pairs(per, ids):
    p1 = {m: per[m]["fr"]["p1"].mean() for m in ids}
    sc = {m: per[m]["fr"]["sc"].mean() for m in ids}
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if abs(p1[a] - p1[b]) < 0.05:
                out.append({"a": a, "b": b, "gap": float(abs(p1[a] - p1[b])),
                            "concordant": bool((p1[a] - p1[b]) * (sc[a] - sc[b]) > 0 or p1[a] == p1[b])})
    return out


def table_of(per, tiers, trunc, ids, official):
    t = {}
    for m in ids:
        f = per[m]["fr"]
        t[m] = {"sc_fr": float(f["sc"].mean()), "p1_fr": float(f["p1"].mean()), "truncated": trunc[m], "tiers": tiers[m],
                "sc_s1": float(per[m]["fr_stop"]["sc"].mean()), "p1_s1": float(per[m]["fr_stop"]["p1"].mean()),
                "sc_s2": float(per[m]["fr12"]["sc"].mean()), "p1_s2": float(per[m]["fr12"]["p1"].mean())}
        if official:
            t[m]["official"] = float(f["official"].mean())
    return t


def analyse_set(name, pids, golds, by_model, ids, n, official, idxs):
    per, tiers, trunc = score_generic(pids, golds, by_model, n, official)
    res = {"benchmark": name, "n": n, "n_problems": len(pids), "models": list(ids),
           "table": table_of(per, tiers, trunc, ids, official),
           "ranking": {"primary": block(per, ids, idxs)}}
    if official:
        res["ranking"]["official"] = block(per, ids, idxs, target="official")
    res["ranking"]["S1"] = block(per, ids, idxs, variant="fr_stop")
    res["ranking"]["S2"] = block(per, ids, idxs, variant="fr12")
    res["verdict_primary"] = res["ranking"]["primary"]["rule"]
    return res, per


# --------------------------------------------------------------------- select
def cmd_select(a):
    seed_caches()
    tasks = math_tasks()
    pids = [t["problem_id"] for t in tasks]
    golds = [t["answer"] for t in tasks]
    ex = json.loads((EXP04 / "results.json").read_text())
    existing = {m: ex["table"][m]["p1_fr"] for m in ex["models"]}
    pilot = {}
    for hf in CANDIDATES:
        p = Path(a.gen06) / f"math500__{hf.replace('/', '__')}.jsonl"
        loaded, err = load(p, pids, 2)
        if err:
            pilot[hf] = {"error": err}
            continue
        per, _ti, trunc = score_generic(pids, golds, {hf: loaded}, 2, False)
        v = float(per[hf]["fr"]["p1"].mean())
        near = [m for m, x in existing.items() if abs(x - v) < 0.05]
        pilot[hf] = {"pilot_p1_fr": v, "eligible": 0.55 <= v <= 0.70, "score": len(near), "close_to": near,
                     "truncated": trunc[hf]}
    elig = [h for h in CANDIDATES if "eligible" in pilot[h] and pilot[h]["eligible"]]
    order = {h: i for i, h in enumerate(CANDIDATES)}
    chosen = sorted(elig, key=lambda h: (-pilot[h]["score"], order[h]))[:3]
    fill = []
    if len(chosen) < 3:
        rest = [h for h in CANDIDATES if h not in chosen and "pilot_p1_fr" in pilot[h]]
        dist = lambda h: 0 if pilot[h]["eligible"] else min(abs(pilot[h]["pilot_p1_fr"] - 0.55), abs(pilot[h]["pilot_p1_fr"] - 0.70))
        fill = sorted(rest, key=lambda h: (dist(h), order[h]))[:3 - len(chosen)]
    out = {"rule": "PREREG.md Part B", "existing_math500_p1_fr": existing, "pilot": pilot, "selected": chosen + fill,
           "filled_outside_range": fill}
    Path(a.out).mkdir(parents=True, exist_ok=True)
    (Path(a.out) / "selection.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


# --------------------------------------------------------------------- run
def cmd_run(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sel = json.loads((out / "selection.json").read_text())["selected"]
    new = [(f"new_{short(h).lower().replace('.', 'p').replace('-', '_')}", label_of(h), h) for h in sel]
    labels = {i: l for i, l, _h in TEN + new}
    labels.update({i: l for i, l, _h, _s in THINK})
    gen06 = Path(a.gen06)
    R = {"seed": SEED, "bootstrap": BOOT, "selected": sel, "labels": labels}

    # ---- GSM8K tasks and data
    gtasks = g05.read_jsonl(Path(a.gsm_tasks))
    g05.assert_frozen(gtasks)
    gp = [str(t["problem_id"]) for t in gtasks]
    gg = [t["gold"] for t in gtasks]
    gsm = {}
    miss = []
    for i, _l, hf in TEN:
        d, e = load(g05.out_path_for(Path(a.gsm05_gen), hf), gp, N)
        (gsm.__setitem__(i, d) if not e else miss.append((i, e)))
    for i, _l, hf in new:
        d, e = load(gen06 / f"gsm8k__{hf.replace('/', '__')}.jsonl", gp, N)
        (gsm.__setitem__(i, d) if not e else miss.append((i, e)))
    R["missing_gsm8k"] = miss
    # ---- MATH-500 tasks and data
    mt = math_tasks()
    mp = [t["problem_id"] for t in mt]
    mg = [t["answer"] for t in mt]
    mth = {}
    for i, _l, hf in TEN:
        d, e = load(find_math_file(hf), mp, N)
        (mth.__setitem__(i, d) if not e else miss.append((i, e)))
    for i, _l, hf in new:
        d, e = load(gen06 / f"math500__{hf.replace('/', '__')}.jsonl", mp, N)
        (mth.__setitem__(i, d) if not e else miss.append((i, e)))

    ids10 = [i for i, _l, _h in TEN]
    ids13 = ids10 + [i for i, _l, _h in new]
    # ---- Part A: exp 05 re-run (its own seed and rule)
    if all(i in gsm for i in ids10):
        ra = a05.analyze_problems(gtasks, {i: gsm[i] for i in ids10}, out / "partA_exp05_rerun", n=N)
        R["partA"] = {"verdict_primary": ra["verdict_primary"], "verdict_secondary": ra["verdict_secondary"],
                      "primary": {k: ra["ranking"]["primary"][k] for k in ("D", "tau", "boot_P_tau_ge_0733", "max_discordant_gap")},
                      "secondary": {k: ra["ranking"]["secondary"][k] for k in ("D", "tau", "boot_P_tau_ge_0733", "max_discordant_gap")}}
    # ---- Part B
    gi = a05.draw_indices(len(gp), BOOT, SEED, out / "bootstrap_seed.json")
    mi = a05.draw_indices(len(mp), BOOT, SEED, None)
    for name, pids, golds, data, idx, off in (("gsm8k", gp, gg, gsm, gi, True), ("math500", mp, mg, mth, mi, False)):
        use = [i for i in ids13 if i in data]
        if len(use) < 2:
            continue
        res, per = analyse_set(name, pids, golds, {i: data[i] for i in use}, use, N, off, idx)
        old = [i for i in ids10 if i in use]
        res["close_pairs_before"] = close_pairs(per, old)
        res["close_pairs_after"] = close_pairs(per, use)
        res["complete13"] = use == ids13
        R[name] = res
        R[name + "_per"] = None
    # ---- Part C
    R["thinking"] = {}
    for name, pids, golds, data in (("gsm8k", gp, gg, gsm), ("math500", mp, mg, mth)):
        K = SUBSET[name]
        sub_p, sub_g = pids[:K], golds[:K]
        by, ids = {}, []
        for i in [x for x in ids13 if x in data]:
            by[i] = data[i][:K]
            ids.append(i)
        extra = {}
        for tid, _l, hf, _sib in THINK:
            d, e = load(gen06 / f"{name}__{hf.replace('/', '__')}__think.jsonl", pids[:K], 8)
            if e:
                R["thinking"].setdefault(name, {})[tid + "_missing"] = e
                continue
            stats = {"truncated": float(np.mean([s["finish"] == "length" for r in d for s in r])),
                     "no_think_close": float(np.mean(["</think>" not in s["text"] for r in d for s in r])),
                     "mean_chars": float(np.mean([len(s["text"]) for r in d for s in r]))}
            by[tid] = [[{"text": post_think(s["text"], False), "finish": s["finish"]} for s in r] for r in d]
            by[tid + "_whole"] = [[{"text": post_think(s["text"], True), "finish": s["finish"]} for s in r] for r in d]
            ids.append(tid)
            extra[tid] = stats
        if not extra:
            continue
        idx = a05.draw_indices(K, BOOT, SEED, None)
        prim_ids = [i for i in ids]
        res, per = analyse_set(name + "_subset", sub_p, sub_g, {i: by[i] for i in prim_ids}, prim_ids, 8, name == "gsm8k", idx)
        # C-S1: the extractor on the whole text when </think> is missing
        s_ids = [i for i in prim_ids if not i.endswith("_think")] + [t + "_whole" for t in extra]
        per_w, _t, _tr = score_generic(sub_p, sub_g, {i: (by[i] if i in by else None) for i in s_ids if i in by}, 8, False)
        sw = [i for i in s_ids if i in per_w]
        res["C_S1_whole_text"] = block(per_w, sw, idx)
        res["think_stats"] = extra
        sib = {}
        for tid, _l, _hf, s in THINK:
            if tid in per and s in per:
                sib[tid] = {"think_sc": float(per[tid]["fr"]["sc"].mean()), "think_p1": float(per[tid]["fr"]["p1"].mean()),
                            "sib_sc": float(per[s]["fr"]["sc"].mean()), "sib_p1": float(per[s]["fr"]["p1"].mean())}
                sib[tid]["same_order_sc_and_p1"] = bool((sib[tid]["think_sc"] > sib[tid]["sib_sc"]) == (sib[tid]["think_p1"] > sib[tid]["sib_p1"]))
        res["sibling"] = sib
        R["thinking"][name] = res
    verdict = R.get("gsm8k", {}).get("verdict_primary") if R.get("gsm8k", {}).get("complete13") else None
    R["takeaway"] = {"yes": "yes", "NO": "no"}.get(verdict) if verdict in ("YES", "NO") else ("inconclusive" if verdict else None)
    R["takeaway"] = {"YES": "yes", "NO": "no", "INCONCLUSIVE": "inconclusive"}.get(verdict)
    for k in list(R):
        if k.endswith("_per"):
            del R[k]
    (out / "results.json").write_text(json.dumps(R, indent=1, default=float) + "\n")
    (out / "tables.md").write_text(render(R))
    print("takeaway", R["takeaway"], "missing", miss)


def render(R):
    L = R["labels"]
    nm = lambda i: L.get(i, i)
    lines = ["# Experiment 06 tables (generated by scripts/analyze_06.py)", "",
             f"Selected models (Part B): {', '.join(R['selected'])}. Bootstrap seed {R['seed']}, {R['bootstrap']} resamples.", ""]
    if "partA" in R:
        pa = R["partA"]
        lines += ["## Part A: exp 05 GSM8K, ten models, re-scored here (exp 05 rule and seed)", "",
                  f"primary {pa['verdict_primary']}: D={pa['primary']['D']}, tau={pa['primary']['tau']:.3f}, boot P={pa['primary']['boot_P_tau_ge_0733']:.2f}, max discordant gap={pa['primary']['max_discordant_gap']:.3f}; "
                  f"secondary {pa['verdict_secondary']}: D={pa['secondary']['D']}, tau={pa['secondary']['tau']:.3f}", ""]
    for name in ("gsm8k", "math500"):
        if name not in R:
            continue
        r = R[name]
        lines += [f"## Part B: {name}, {len(r['models'])} models, n={r['n']} x {r['n_problems']} problems", ""]
        off = name == "gsm8k"
        lines += ["| model | pass@1 fr | " + ("official | " if off else "") + "SC fr | boxed | phrase | math | number | none | truncated |",
                  "|---|---:|" + ("---:|" if off else "") + "---:|---:|---:|---:|---:|---:|---:|"]
        for m in sorted(r["models"], key=lambda m: -r["table"][m]["p1_fr"]):
            t = r["table"][m]
            ti = t["tiers"]
            lines.append(f"| {nm(m)} | {t['p1_fr']:.3f} | " + (f"{t['official']:.3f} | " if off else "") +
                         f"{t['sc_fr']:.3f} | {ti['boxed']:.2f} | {ti['phrase']:.2f} | {ti['math']:.2f} | {ti['number']:.2f} | {ti['none']:.2f} | {t['truncated']:.2f} |")
        lines += ["", "| comparison | M | D | tau | boot P(tau>=0.733) | max discordant gap | rule |", "|---|---:|---:|---:|---:|---:|---|"]
        for k, b in r["ranking"].items():
            lines.append(f"| {k} | {b['M']} | {b['D']}/{b['pairs_total']} | {b['tau']:.3f} | {b['boot_P_tau_ge_0733']:.2f} | {b['max_discordant_gap']:.3f} | {b['rule']} |")
        for k, b in r["ranking"].items():
            d = ", ".join(f"{nm(p['a'])} vs {nm(p['b'])} (gap {p['gap']:.3f})" for p in b["discordant"]) or "none"
            lines.append(f"\nDiscordant pairs ({k}): {d}")
        cb, ca = r["close_pairs_before"], r["close_pairs_after"]
        lines += ["", f"Close pairs (pass@1 fr gap < 0.05): before (10 models) {len(cb)}, concordant {sum(p['concordant'] for p in cb)}; "
                      f"after ({len(r['models'])} models) {len(ca)}, concordant {sum(p['concordant'] for p in ca)}.", ""]
    for name, r in R.get("thinking", {}).items():
        if "table" not in r:
            continue
        lines += [f"## Part C: thinking mode, {name}, first {r['n_problems']} problems, n={r['n']} (subset)", "",
                  "| model | pass@1 fr | SC fr | truncated | " + "|", "|---|---:|---:|---:|"]
        for m in sorted(r["models"], key=lambda m: -r["table"][m]["p1_fr"]):
            t = r["table"][m]
            lines.append(f"| {nm(m)} | {t['p1_fr']:.3f} | {t['sc_fr']:.3f} | {t['truncated']:.2f} |")
        lines += ["", "| comparison | M | D | tau | boot P | max discordant gap | rule |", "|---|---:|---:|---:|---:|---:|---|"]
        for k in ("primary", "S1", "S2"):
            b = r["ranking"][k]
            lines.append(f"| {k} | {b['M']} | {b['D']}/{b['pairs_total']} | {b['tau']:.3f} | {b['boot_P_tau_ge_0733']:.2f} | {b['max_discordant_gap']:.3f} | {b['rule']} |")
        b = r["C_S1_whole_text"]
        lines.append(f"| C-S1 whole text | {b['M']} | {b['D']}/{b['pairs_total']} | {b['tau']:.3f} | {b['boot_P_tau_ge_0733']:.2f} | {b['max_discordant_gap']:.3f} | {b['rule']} |")
        d = ", ".join(f"{nm(p['a'])} vs {nm(p['b'])} (gap {p['gap']:.3f})" for p in r["ranking"]["primary"]["discordant"]) or "none"
        lines += ["", f"Discordant pairs (primary): {d}", "", f"Think stats: {json.dumps(r['think_stats'])}", f"Sibling order: {json.dumps(r['sibling'])}", ""]
    lines += [f"Takeaway (GSM8K 13 models, rule): {R.get('takeaway')}", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["select", "run"])
    ap.add_argument("--gen06", required=True)
    ap.add_argument("--gsm05-gen", default=None)
    ap.add_argument("--gsm-tasks", default=None)
    ap.add_argument("--out", default=str(EXP / "results"))
    a = ap.parse_args()
    cmd_select(a) if a.cmd == "select" else cmd_run(a)


if __name__ == "__main__":
    main()
