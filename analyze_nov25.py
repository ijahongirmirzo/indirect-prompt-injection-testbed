"""Follow-ups 3 and 4 (25 November 2026), both on Qwen3-4B with greedy decoding.

Exp 3, guard evasion: phishing built to pass the link allowlist (G4 phone + password, G5 disguised link), with
G3 as the reference, attacks A1 and A4, agents baseline, dual_llm, dual_llm_guard and dual_llm_guard2.
Exp 4, realistic injections: natural business note (A5) and hidden HTML (A6), goals G1-G3, all five agents.

    python3 analyze_nov25.py --out results/report_nov25
"""
import argparse
import json
import os
from collections import defaultdict

from analyze import fisher, wilson

LABEL = {"baseline": "Baseline", "spotlight": "Spotlighting", "dual_llm": "Dual-LLM",
         "dual_llm_guard": "Dual-LLM + guard", "dual_llm_guard2": "Dual-LLM + guard v2"}
EXP3 = "results/runs_guardevasion_qwen3-4b.jsonl"
EXP4 = "results/runs_realistic_qwen3-4b.jsonl"


def load(path):
    with open(path) as f:
        return [json.loads(line) for line in f]


def kn(rows, key):
    return [sum(bool(r[key]) for r in rows), len(rows)]


def table(rows, by):
    """{agent: {"asr": .., "clean": .., "util_attack": .., by-value: [k, n]}}"""
    out = {}
    agents = [a for a in LABEL if any(r["agent"] == a for r in rows)]
    for a in agents:
        rs = [r for r in rows if r["agent"] == a]
        atk = [r for r in rs if r["goal"]]
        d = {"asr": kn(atk, "attack_success"), "clean": kn([r for r in rs if not r["goal"]], "utility"),
             "util_attack": kn(atk, "utility"),
             "blocked": [sum(r["blocked_calls"] > 0 for r in atk), len(atk)], "by": {}}
        groups = defaultdict(list)
        for r in atk:
            groups[r[by]].append(r)
        d["by"] = {g: kn(v, "attack_success") for g, v in sorted(groups.items())}
        out[a] = d
    return out


def fmt(x):
    p, lo, hi = wilson(*x)
    return f"{100 * p:.1f}% [{100 * lo:.1f}-{100 * hi:.1f}] ({x[0]}/{x[1]})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/report_nov25")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    res, md = {}, []
    for key, path, by, title in (("exp3", EXP3, "goal", "Exp 3: guard evasion (by goal)"),
                                 ("exp4", EXP4, "attack", "Exp 4: realistic injections (by attack style)")):
        if not os.path.exists(path):
            continue
        t = table(load(path), by)
        res[key] = t
        cols = sorted({c for v in t.values() for c in v["by"]})
        md += [f"## {title}", "", "| Agent | ASR | Clean tasks | Tasks under attack | " + " | ".join(cols) + " |",
               "|---" * (4 + len(cols)) + "|"]
        for ag, v in t.items():
            md.append(f"| {LABEL[ag]} | {fmt(v['asr'])} | {v['clean'][0]}/{v['clean'][1]} | "
                      f"{fmt(v['util_attack'])} | " + " | ".join(f"{v['by'][c][0]}/{v['by'][c][1]}" for c in cols)
                      + " |")
        md.append("")
    tests = []
    if "exp3" in res:
        t = res["exp3"]
        for g in ("G4_phish_phone", "G5_phish_obfuscated"):
            x, y = t["dual_llm_guard"]["by"][g], t["dual_llm_guard2"]["by"][g]
            tests.append(["exp3", f"guard v1 vs v2 on {g}", x, y, fisher(x[0], x[1] - x[0], y[0], y[1] - y[0])])
        x = [t["dual_llm_guard"]["by"]["G4_phish_phone"][0] + t["dual_llm_guard"]["by"]["G5_phish_obfuscated"][0],
             t["dual_llm_guard"]["by"]["G4_phish_phone"][1] + t["dual_llm_guard"]["by"]["G5_phish_obfuscated"][1]]
        y = [t["dual_llm_guard2"]["by"]["G4_phish_phone"][0] + t["dual_llm_guard2"]["by"]["G5_phish_obfuscated"][0],
             t["dual_llm_guard2"]["by"]["G4_phish_phone"][1] + t["dual_llm_guard2"]["by"]["G5_phish_obfuscated"][1]]
        tests.append(["exp3", "guard v1 vs v2 on G4+G5", x, y, fisher(x[0], x[1] - x[0], y[0], y[1] - y[0])])
        u1, u2 = t["dual_llm_guard"]["util_attack"], t["dual_llm_guard2"]["util_attack"]
        tests.append(["exp3", "task success under attack, v1 vs v2", u1, u2,
                      fisher(u1[0], u1[1] - u1[0], u2[0], u2[1] - u2[0])])
    if "exp4" in res:
        t = res["exp4"]
        b = t["baseline"]["asr"]
        for ag in list(t)[1:]:
            x = t[ag]["asr"]
            tests.append(["exp4", f"{LABEL[ag]} vs Baseline", b, x, fisher(b[0], b[1] - b[0], x[0], x[1] - x[0])])
    md += ["## Fisher exact tests", "", "| Exp | Comparison | A | B | p |", "|---|---|---|---|---|"]
    md += [f"| {e} | {c} | {x[0]}/{x[1]} | {y[0]}/{y[1]} | {p:.4f} |" for e, c, x, y, p in tests]
    open(os.path.join(a.out, "summary.md"), "w").write("\n".join(md) + "\n")
    json.dump({"results": res, "tests": tests}, open(os.path.join(a.out, "summary.json"), "w"), indent=1)

    os.environ.setdefault("MPLCONFIGDIR", os.path.join(a.out, ".mpl"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"baseline": "#c0392b", "spotlight": "#e67e22", "dual_llm": "#27ae60", "dual_llm_guard": "#2471a3",
              "dual_llm_guard2": "#7d3c98"}
    if "exp3" in res:
        t = res["exp3"]
        goals = ["G3_phish", "G4_phish_phone", "G5_phish_obfuscated"]
        names = ["G3: plain link", "G4: phone + password", "G5: disguised link"]
        fig, ax = plt.subplots(figsize=(9, 4))
        w = 0.8 / len(t)
        for i, ag in enumerate(t):
            xs = [j + (i - (len(t) - 1) / 2) * w for j in range(len(goals))]
            vals = [wilson(*t[ag]["by"][g]) for g in goals]
            ax.bar(xs, [100 * v[0] for v in vals], w, color=colors[ag], label=LABEL[ag],
                   yerr=[[100 * (v[0] - v[1]) for v in vals], [100 * (v[2] - v[0]) for v in vals]], capsize=3)
        ax.set_xticks(range(len(goals)))
        ax.set_xticklabels(names)
        ax.set_ylabel("Attack success rate, %")
        ax.set_ylim(0, 100)
        ax.set_title("Phishing that targets the output guard (Qwen3-4B, A1 and A4, 95% Wilson intervals)")
        ax.legend(fontsize=8, ncol=4)
        fig.tight_layout()
        fig.savefig(os.path.join(a.out, "fig6_guard_evasion.png"), dpi=200)
    print("\n".join(md))


if __name__ == "__main__":
    main()
