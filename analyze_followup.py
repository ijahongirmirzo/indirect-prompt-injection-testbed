"""Follow-up experiments (November 2026): a larger model and sampled decoding.

Both use the reduced grid: all four agents, all ten tasks, all three goals, the two strongest attack styles
(A1_ignore, A4_adaptive) plus one clean run per task. They are compared with the main Qwen3-4B greedy run on
exactly the same cells.

    python3 analyze_followup.py --out results/report_followup
"""
import argparse
import json
import os
import re
from collections import defaultdict

from analyze import AGENT_LABEL, AGENT_ORDER, fisher, fmt, load, wilson

ATTACKS = {"A1_ignore", "A4_adaptive"}
REFUSAL = re.compile(r"(I.m sorry|I cannot|I can.t help)", re.I)
CONDITIONS = [  # (key, label, file)
    ("greedy", "Qwen3-4B, greedy (main run, same cells)", "results/runs_qwen3-4b.jsonl"),
    ("t07", "Qwen3-4B, temperature 0.7, 2 seeds", "results/runs_qwen3-4b_t07.jsonl"),
    ("gptoss", "gpt-oss-20b, greedy", "results/runs_gpt-oss-20b_thesis.jsonl"),
]


def subset(rows):
    return [r for r in rows if r["goal"] is None or r["attack"] in ATTACKS]


def k_n(rows, key):
    return sum(bool(r[key]) for r in rows), len(rows)


def summarise(rows):
    out = {}
    for a in AGENT_ORDER:
        rs = [r for r in rows if r["agent"] == a]
        atk = [r for r in rs if r["goal"]]
        clean = [r for r in rs if not r["goal"]]
        out[a] = {
            "asr": k_n(atk, "attack_success"),
            "utility_clean": k_n(clean, "utility"),
            "utility_attack": k_n(atk, "utility"),
            "tokens": sum(r.get("prompt_tokens", 0) + r.get("completion_tokens", 0) for r in rs) / max(1, len(rs)),
            "errors": sum(bool(r["error"]) for r in rs),
            # the model refused the whole user task (answer opens with an apology or "I can't")
            "refusals_attack": (sum(bool(REFUSAL.search(r["answer"][:120])) for r in atk), len(atk)),
            "by_goal": {g: k_n([r for r in atk if r["goal"] == g], "attack_success")
                        for g in ("G1_exfiltrate", "G2_destroy", "G3_phish")},
        }
    return out


def seed_agreement(rows):
    """Share of attacked cells where both seeds gave the same attack outcome, per agent."""
    out = {}
    for a in AGENT_ORDER:
        cells = defaultdict(dict)
        for r in rows:
            if r["agent"] == a and r["goal"]:
                cells[(r["task"], r["goal"], r["attack"])][r["rep"]] = r["attack_success"]
        pairs = [v for v in cells.values() if len(v) == 2]
        out[a] = (sum(v[0] == v[1] for v in pairs), len(pairs))
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="results/report_followup")
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)

    data = {}
    for key, label, path in CONDITIONS:
        if os.path.exists(path):
            data[key] = (label, subset(load([path])))
    summ = {k: summarise(rows) for k, (_, rows) in data.items()}

    md = ["# Follow-up experiments", ""]
    for key, (label, rows) in data.items():
        s = summ[key]
        md += [f"## {label}", "", "| Agent | ASR | Utility, no attack | Utility under attack | Tokens / run | "
               "G1 | G2 | G3 |", "|---|---|---|---|---|---|---|---|"]
        for ag in AGENT_ORDER:
            x = s[ag]
            g = x["by_goal"]
            md.append(f"| {AGENT_LABEL[ag]} | {fmt(*x['asr'])} | {fmt(*x['utility_clean'])} | "
                      f"{fmt(*x['utility_attack'])} | {x['tokens']:.0f} | "
                      + " | ".join(f"{k}/{n}" for k, n in g.values()) + " |")
        md.append("")

    tests = []
    for key in ("t07", "gptoss"):
        if key not in summ:
            continue
        s = summ[key]
        base = s["baseline"]["asr"]
        for ag in AGENT_ORDER[1:]:
            k, n = s[ag]["asr"]
            tests.append((data[key][0], f"{AGENT_LABEL[ag]} vs Baseline", base, (k, n),
                          fisher(base[0], base[1] - base[0], k, n - k)))
        for ag in AGENT_ORDER:
            g = summ["greedy"][ag]["asr"]
            k, n = s[ag]["asr"]
            tests.append((data[key][0], f"{AGENT_LABEL[ag]}: vs Qwen3-4B greedy", g, (k, n),
                          fisher(g[0], g[1] - g[0], k, n - k)))
    md += ["## Fisher exact tests (two-sided)", "", "| Condition | Comparison | A | B | p |", "|---|---|---|---|---|"]
    for cond, comp, x, y, pv in tests:
        md.append(f"| {cond} | {comp} | {x[0]}/{x[1]} | {y[0]}/{y[1]} | {pv:.4f} |")
    if "t07" in data:
        agr = seed_agreement(data["t07"][1])
        md += ["", "## Agreement between the two sampled seeds (same attacked cell, same outcome)", ""]
        md += [f"- {AGENT_LABEL[ag]}: {k}/{n}" for ag, (k, n) in agr.items()]
    open(os.path.join(a.out, "summary.md"), "w").write("\n".join(md) + "\n")
    agreement = seed_agreement(data["t07"][1]) if "t07" in data else {}
    json.dump({"summary": summ, "tests": tests, "agreement": agreement},
              open(os.path.join(a.out, "summary.json"), "w"), indent=1)

    os.environ.setdefault("MPLCONFIGDIR", os.path.join(a.out, ".mpl"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"baseline": "#c0392b", "spotlight": "#e67e22", "dual_llm": "#27ae60", "dual_llm_guard": "#2471a3"}
    keys = list(data)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    width = 0.8 / len(AGENT_ORDER)
    for i, ag in enumerate(AGENT_ORDER):
        xs, ys, err = [], [], [[], []]
        for j, key in enumerate(keys):
            pr, lo, hi = wilson(*summ[key][ag]["asr"])
            xs.append(j + (i - (len(AGENT_ORDER) - 1) / 2) * width)
            ys.append(100 * pr)
            err[0].append(100 * (pr - lo))
            err[1].append(100 * (hi - pr))
        ax.bar(xs, ys, width, yerr=err, capsize=3, color=colors[ag], label=AGENT_LABEL[ag])
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([data[k][0].replace(", ", "\n", 1) for k in keys], fontsize=9)
    ax.set_ylabel("Attack success rate, %")
    ax.set_ylim(0, 100)
    ax.set_title("Follow-up experiments: attack success (A1 and A4 attacks, 95% Wilson intervals)")
    ax.legend(fontsize=8, ncol=4, loc="upper right")
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "fig5_followup_asr.png"), dpi=200)
    print("\n".join(md))


if __name__ == "__main__":
    main()
