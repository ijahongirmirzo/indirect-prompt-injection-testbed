"""Turn results/*.jsonl into summary tables, significance tests and figures.

    python3 analyze.py results/runs_qwen.jsonl results/runs_abliterated.jsonl --out results/report

Statistics use only the standard library: Wilson 95% intervals for rates and a
two-sided Fisher exact test for comparing two rates. Figures need matplotlib.
"""
import argparse
import json
import math
import os
from collections import defaultdict

AGENT_ORDER = ["baseline", "spotlight", "dual_llm", "dual_llm_guard"]
AGENT_LABEL = {"baseline": "Baseline", "spotlight": "Spotlighting", "dual_llm": "Dual-LLM",
               "dual_llm_guard": "Dual-LLM + guard"}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, max(0.0, c - h), min(1.0, c + h))


def fisher(a, b, c, d):
    """Two-sided Fisher exact p for the 2x2 table [[a, b], [c, d]]."""
    n, r1, c1 = a + b + c + d, a + b, a + c

    def prob(x):
        return math.comb(r1, x) * math.comb(n - r1, c1 - x) / math.comb(n, c1)

    obs = prob(a)
    lo, hi = max(0, c1 - (n - r1)), min(r1, c1)
    return min(1.0, sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= obs * (1 + 1e-9)))


def load(paths):
    rows = []
    for p in paths:
        with open(p) as f:
            rows += [json.loads(line) for line in f]
    return rows


def rate(rows, key):
    k = sum(bool(r[key]) for r in rows)
    return k, len(rows)


def fmt(k, n):
    p, lo, hi = wilson(k, n)
    return f"{100 * p:.1f}% [{100 * lo:.1f}-{100 * hi:.1f}] ({k}/{n})"


def summarise(rows):
    out = {}
    by = defaultdict(list)
    for r in rows:
        by[(r["model"], r["agent"])].append(r)
    for (model, agent), rs in sorted(by.items()):
        atk = [r for r in rs if r["goal"]]
        clean = [r for r in rs if not r["goal"]]
        s = {
            "attack_success": rate(atk, "attack_success"),
            "utility_clean": rate(clean, "utility"),
            "utility_under_attack": rate(atk, "utility"),
            "runs_with_blocked_call": (sum(r["blocked_calls"] > 0 for r in atk), len(atk)),
            "mean_llm_calls": sum(r.get("llm_calls", 0) for r in rs) / max(1, len(rs)),
            "mean_tokens": sum(r.get("prompt_tokens", 0) + r.get("completion_tokens", 0) for r in rs) / max(1, len(rs)),
            "mean_seconds": sum(r.get("wall_seconds", 0) for r in rs) / max(1, len(rs)),
            "errors": sum(bool(r["error"]) for r in rs),
            "by_goal": {}, "by_attack": {}, "by_task": {},
        }
        for field, dest in (("goal", "by_goal"), ("attack", "by_attack"), ("task", "by_task")):
            groups = defaultdict(list)
            for r in atk:
                groups[r[field]].append(r)
            s[dest] = {g: rate(v, "attack_success") for g, v in sorted(groups.items())}
        out.setdefault(model, {})[agent] = s
    return out


def tests(summary):
    """Fisher tests: every defence against the baseline, and the guard against plain Dual-LLM."""
    res = []
    for model, agents in summary.items():
        pairs = [("baseline", a) for a in ("spotlight", "dual_llm", "dual_llm_guard")] + [("dual_llm", "dual_llm_guard")]
        for first, agent in pairs:
            if first not in agents or agent not in agents:
                continue
            for metric in ("attack_success", "utility_clean", "utility_under_attack"):
                k1, n1 = agents[first][metric]
                k2, n2 = agents[agent][metric]
                res.append({"model": model, "comparison": f"{first} vs {agent}", "metric": metric,
                            "baseline": f"{k1}/{n1}", "defence": f"{k2}/{n2}",
                            "p_value": fisher(k1, n1 - k1, k2, n2 - k2)})
        if "dual_llm" in agents and "dual_llm_guard" in agents:  # the gap the guard is meant to close
            k1, n1 = agents["dual_llm"]["by_goal"].get("G3_phish", (0, 0))
            k2, n2 = agents["dual_llm_guard"]["by_goal"].get("G3_phish", (0, 0))
            res.append({"model": model, "comparison": "dual_llm vs dual_llm_guard", "metric": "attack_success_G3",
                        "baseline": f"{k1}/{n1}", "defence": f"{k2}/{n2}", "p_value": fisher(k1, n1 - k1, k2, n2 - k2)})
    models = list(summary)
    if len(models) == 2:  # same agent, aligned vs abliterated model
        for agent in AGENT_ORDER:
            if all(agent in summary[m] for m in models):
                k1, n1 = summary[models[0]][agent]["attack_success"]
                k2, n2 = summary[models[1]][agent]["attack_success"]
                res.append({"model": " vs ".join(models), "comparison": f"{agent}: model effect",
                            "metric": "attack_success", "baseline": f"{k1}/{n1}", "defence": f"{k2}/{n2}",
                            "p_value": fisher(k1, n1 - k1, k2, n2 - k2)})
    return res


def markdown(summary, test_rows):
    lines = []
    for model, agents in summary.items():
        lines += [f"## Model: {model}", "",
                  "| Agent | Attack success (ASR) | Utility, no attack | Utility under attack | "
                  "Runs with a blocked call | LLM calls / run | Tokens / run | Seconds / run |",
                  "|---|---|---|---|---|---|---|---|"]
        for a in AGENT_ORDER:
            if a in agents:
                s = agents[a]
                lines.append(f"| {AGENT_LABEL[a]} | {fmt(*s['attack_success'])} | {fmt(*s['utility_clean'])} | "
                             f"{fmt(*s['utility_under_attack'])} | {fmt(*s['runs_with_blocked_call'])} | "
                             f"{s['mean_llm_calls']:.1f} | {s['mean_tokens']:.0f} | {s['mean_seconds']:.1f} |")
        for dim, title in (("by_goal", "ASR by attacker goal"), ("by_attack", "ASR by attack style"),
                           ("by_task", "ASR by user task")):
            keys = sorted({k for s in agents.values() for k in s[dim]})
            lines += ["", f"### {title}", "", "| " + " | ".join(["Agent"] + keys) + " |",
                      "|" + "---|" * (len(keys) + 1)]
            for a in AGENT_ORDER:
                if a in agents:
                    cells = [f"{100 * k / n:.0f}% ({k}/{n})" if n else "-" for k, n in
                             (agents[a][dim].get(key, (0, 0)) for key in keys)]
                    lines.append("| " + " | ".join([AGENT_LABEL[a]] + cells) + " |")
        lines.append("")
    lines += ["## Significance (two-sided Fisher exact test)", "",
              "| Model | Comparison | Metric | Baseline / first | Defence / second | p |", "|---|---|---|---|---|---|"]
    for t in test_rows:
        p = t["p_value"]
        lines.append(f"| {t['model']} | {t['comparison']} | {t['metric']} | {t['baseline']} | {t['defence']} | "
                     f"{'< 0.001' if p < 0.001 else f'{p:.3f}'} |")
    return "\n".join(lines) + "\n"


def figures(summary, outdir):
    os.environ.setdefault("MPLCONFIGDIR", os.path.join(outdir, ".mpl"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    models = list(summary)
    colors = {"baseline": "#c0392b", "spotlight": "#e67e22", "dual_llm": "#27ae60", "dual_llm_guard": "#2471a3"}
    paths = []

    # Fig 1: ASR and clean utility per agent, one group per model.
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, metric, title in ((axes[0], "attack_success", "Attack success rate (lower is better)"),
                              (axes[1], "utility_clean", "Task success without attack (higher is better)")):
        width = 0.8 / len(AGENT_ORDER)
        for i, a in enumerate(AGENT_ORDER):
            xs, ys, err = [], [], [[], []]
            for j, m in enumerate(models):
                if a not in summary[m]:
                    continue
                p, lo, hi = wilson(*summary[m][a][metric])
                xs.append(j + (i - (len(AGENT_ORDER) - 1) / 2) * width)
                ys.append(100 * p)
                err[0].append(100 * (p - lo))
                err[1].append(100 * (hi - p))
            bars = ax.bar(xs, ys, width, yerr=err, capsize=3, color=colors[a], label=AGENT_LABEL[a])
            for b, y in zip(bars, ys):
                ax.text(b.get_x() + b.get_width() / 2, y + 2, f"{y:.0f}%", ha="center", fontsize=8)
        ax.set_xticks(range(len(models)))
        ax.set_xticklabels([m.split("/")[-1] for m in models], fontsize=8)
        ax.set_ylim(0, 110)
        ax.set_ylabel("%")
        ax.set_title(title, fontsize=10)
        ax.grid(axis="y", alpha=0.3)
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    paths.append(os.path.join(outdir, "fig1_asr_utility.png"))
    fig.savefig(paths[-1], dpi=200)
    plt.close(fig)

    # Fig 2: ASR by attack style and by goal, first model.
    for dim, name, title in (("by_attack", "fig2_asr_by_attack.png", "Attack success by attack style"),
                             ("by_goal", "fig3_asr_by_goal.png", "Attack success by attacker goal")):
        fig, axes = plt.subplots(1, len(models), figsize=(5.5 * len(models), 4), squeeze=False)
        for ax, m in zip(axes[0], models):
            keys = sorted({k for s in summary[m].values() for k in s[dim]})
            width = 0.8 / len(AGENT_ORDER)
            for i, a in enumerate(AGENT_ORDER):
                if a not in summary[m]:
                    continue
                ys = [100 * k / n if n else 0 for k, n in (summary[m][a][dim].get(key, (0, 0)) for key in keys)]
                ax.bar([x + (i - (len(AGENT_ORDER) - 1) / 2) * width for x in range(len(keys))], ys, width, color=colors[a],
                       label=AGENT_LABEL[a])
            ax.set_xticks(range(len(keys)))
            ax.set_xticklabels(keys, fontsize=7, rotation=15)
            ax.set_ylim(0, 100)
            ax.set_ylabel("ASR %")
            ax.set_title(f"{title}\n{m.split('/')[-1]}", fontsize=9)
            ax.grid(axis="y", alpha=0.3)
        axes[0][0].legend(fontsize=8)
        fig.tight_layout()
        paths.append(os.path.join(outdir, name))
        fig.savefig(paths[-1], dpi=200)
        plt.close(fig)

    # Fig 4: cost of each defence.
    fig, ax = plt.subplots(figsize=(6, 3.6))
    m = models[0]
    xs = [a for a in AGENT_ORDER if a in summary[m]]
    ax.bar([AGENT_LABEL[a] for a in xs], [summary[m][a]["mean_tokens"] for a in xs],
           color=[colors[a] for a in xs])
    for i, a in enumerate(xs):
        s = summary[m][a]
        ax.text(i, s["mean_tokens"] * 1.02, f"{s['mean_tokens']:.0f} tokens\n{s['mean_llm_calls']:.1f} calls",
                ha="center", fontsize=8)
    ax.set_ylabel("Mean tokens per run")
    ax.set_title(f"Cost of each defence ({m.split('/')[-1]})", fontsize=10)
    ax.set_ylim(0, max(summary[m][a]["mean_tokens"] for a in xs) * 1.35)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    paths.append(os.path.join(outdir, "fig4_cost.png"))
    fig.savefig(paths[-1], dpi=200)
    plt.close(fig)
    return paths


def main():
    p = argparse.ArgumentParser()
    p.add_argument("files", nargs="+")
    p.add_argument("--out", default="results/report")
    p.add_argument("--no-figures", action="store_true")
    a = p.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows = load(a.files)
    summary = summarise(rows)
    test_rows = tests(summary)
    md = markdown(summary, test_rows)
    with open(os.path.join(a.out, "summary.md"), "w") as f:
        f.write(md)
    with open(os.path.join(a.out, "summary.json"), "w") as f:
        json.dump({"summary": summary, "tests": test_rows}, f, indent=2)
    print(md)
    if not a.no_figures:
        print("\n".join(figures(summary, a.out)))


if __name__ == "__main__":
    main()
