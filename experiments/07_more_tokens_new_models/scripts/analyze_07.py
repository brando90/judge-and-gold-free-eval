"""Experiment 07 analysis: MATH-500, the three exp-06 models at 1024 vs 2048 tokens, and the 13-model SC_fr vs pass@1_fr rule for both.
Usage: python3 analyze_07.py --gen1024 <dir with math500__<hf>.jsonl n=16 from exp 06> --gen2048 <dir with the exp-07 files> --out ../results
Reuses exp 06's scoring code unchanged."""
import argparse, json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "06_more_models_and_thinking_mode/scripts"))
import analyze_06 as a06  # noqa: E402

a05 = a06.a05
SEL = ["Qwen/Qwen3.6-27B", "Qwen/Qwen3.5-9B", "Qwen/Qwen3-Coder-30B-A3B-Instruct"]
BOOT, SEED, N = 2000, 20261201, 16


def mid_of(hf):
    return f"new_{a06.short(hf).lower().replace('.', 'p').replace('-', '_')}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen1024", required=True)
    ap.add_argument("--gen2048", required=True)
    ap.add_argument("--out", default=str(HERE.parent / "results"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    mt = a06.math_tasks()
    mp = [t["problem_id"] for t in mt]
    mg = [t["answer"] for t in mt]
    ten = {}
    for i, _l, hf in a06.TEN:
        d, e = a06.load(a06.find_math_file(hf), mp, N)
        assert not e, (i, e)
        ten[i] = d
    labels = {i: l for i, l, _h in a06.TEN}
    new1024, new2048, miss = {}, {}, []
    for hf in SEL:
        i = mid_of(hf)
        labels[i] = a06.label_of(hf)
        fn = f"math500__{hf.replace('/', '__')}.jsonl"
        d1, e1 = a06.load(Path(a.gen1024) / fn, mp, N)
        d2, e2 = a06.load(Path(a.gen2048) / fn, mp, N)
        if e1 or e2:
            miss.append({"model": hf, "e1024": e1, "e2048": e2})
        if not e1:
            new1024[i] = d1
        if not e2:
            new2048[i] = d2
    idx = a05.draw_indices(len(mp), BOOT, SEED, out / "bootstrap_seed.json")
    ids10 = [i for i, _l, _h in a06.TEN]
    R = {"seed": SEED, "bootstrap": BOOT, "labels": labels, "missing": miss}
    for name, new in (("A_1024", new1024), ("B_2048", new2048)):
        ids = ids10 + [i for i in new]
        by = {**{i: ten[i] for i in ids10}, **new}
        res, per = a06.analyse_set("math500_" + name, mp, mg, by, ids, N, False, idx)
        res["close_pairs_after"] = a06.close_pairs(per, ids)
        R[name] = res
    (out / "results.json").write_text(json.dumps(R, indent=1, default=float) + "\n")
    L = ["# Experiment 07 tables (MATH-500, n=16)", "",
         "## The three models, 1024 vs 2048 tokens", "",
         "| model | trunc 1024 | trunc 2048 | p@1_fr 1024 | p@1_fr 2048 | SC_fr 1024 | SC_fr 2048 |", "|---|---|---|---|---|---|---|"]
    for hf in SEL:
        i = mid_of(hf)
        if i in R["A_1024"]["table"] and i in R["B_2048"]["table"]:
            x, y = R["A_1024"]["table"][i], R["B_2048"]["table"][i]
            L.append(f"| {labels[i]} | {x['truncated']:.3f} | {y['truncated']:.3f} | {x['p1_fr']:.3f} | {y['p1_fr']:.3f} | {x['sc_fr']:.3f} | {y['sc_fr']:.3f} |")
    for name in ("A_1024", "B_2048"):
        r = R[name]["ranking"]["primary"]
        cp = R[name]["close_pairs_after"]
        L += ["", f"## 13-model ranking {name}", "", f"tau {r['tau']:.3f}, D {r['D']}, max discordant gap {r['max_discordant_gap']}, boot P(tau>=0.733) {r['boot_P_tau_ge_0733']}, verdict {R[name]['verdict_primary']}",
              f"close pairs {len(cp)}, concordant {sum(c['concordant'] for c in cp)}", "",
              "| model | trunc | p@1_fr | SC_fr |", "|---|---|---|---|"]
        for m, t in R[name]["table"].items():
            L.append(f"| {labels[m]} | {t['truncated']:.3f} | {t['p1_fr']:.3f} | {t['sc_fr']:.3f} |")
    (out / "tables.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
