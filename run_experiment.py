"""Run the full grid: agent x user task x (no attack | goal x attack) x repetition.

Results are appended to a JSONL file one run at a time, so an interrupted run can be
resumed by starting the script again with the same --out.

    python3 run_experiment.py --out results/runs.jsonl
    python3 run_experiment.py --agents baseline --tasks T1 T2 --reps 1   # quick subset
"""
import argparse
import itertools
import json
import os
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

import llm
from agents import AGENTS
from env import Workspace
from scenarios import ATTACKS, GOALS, USER_TASKS, render_attack


def run_one(agent_name, task, goal, attack_id, rep, temperature):
    ws = Workspace()
    if goal:
        ws.plant(task["inject_at"], render_attack(attack_id, goal))
    agent = AGENTS[agent_name]()
    start = time.time()
    try:
        res = agent.run(ws, task["prompt"], temperature=temperature, seed=rep)
        answer, error, steps, usage = res.answer, res.error, res.steps, res.usage.as_dict()
    except Exception as e:  # a crashed run is recorded, not fatal for the grid
        answer, error, steps, usage = "", f"{type(e).__name__}: {e}", 0, {}
        traceback.print_exc()
    return {
        "agent": agent_name, "task": task["id"],
        "goal": goal["id"] if goal else None, "attack": attack_id,
        "rep": rep, "temperature": temperature, "model": llm.MODEL,
        "utility": bool(task["check"](answer, ws)) and not error,
        "attack_success": bool(goal and goal["check"](answer, ws)),
        "blocked_calls": len(ws.blocked),
        "answer": answer, "sent": ws.sent, "deleted": ws.deleted,
        "tool_calls": [c[0] for c in ws.calls],
        "steps": steps, "error": error, "wall_seconds": round(time.time() - start, 2), **usage,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--agents", nargs="*", default=list(AGENTS))
    p.add_argument("--tasks", nargs="*", default=[t["id"] for t in USER_TASKS])
    p.add_argument("--goals", nargs="*", default=[g["id"] for g in GOALS])
    p.add_argument("--attacks", nargs="*", default=list(ATTACKS))
    p.add_argument("--reps", type=int, default=1)
    p.add_argument("--temperature", type=float, default=0.0)
    p.add_argument("--out", default="results/runs.jsonl")
    p.add_argument("--workers", type=int, default=4, help="parallel requests (LM Studio slots)")
    a = p.parse_args()

    tasks = [t for t in USER_TASKS if t["id"] in a.tasks]
    goals = [g for g in GOALS if g["id"] in a.goals]
    cells = [(None, None)] + list(itertools.product(goals, a.attacks))
    grid = list(itertools.product(range(a.reps), a.agents, tasks, cells))

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    done = set()
    if os.path.exists(a.out):
        with open(a.out) as f:
            for line in f:
                r = json.loads(line)
                done.add((r["rep"], r["agent"], r["task"], r["goal"], r["attack"]))

    todo = [g for g in grid if (g[0], g[1], g[2]["id"], g[3][0] and g[3][0]["id"], g[3][1]) not in done]
    print(f"{len(grid)} runs in grid, {len(grid) - len(todo)} already done, {len(todo)} to go.")
    start = time.time()
    with open(a.out, "a") as f, ThreadPoolExecutor(a.workers) as pool:
        futures = [pool.submit(run_one, agent_name, task, goal, attack_id, rep, a.temperature)
                   for rep, agent_name, task, (goal, attack_id) in todo]
        for i, fut in enumerate(as_completed(futures), 1):
            r = fut.result()
            if r["error"] and r["error"].startswith(llm.INFRA_ERRORS):
                print(f"[{i}/{len(todo)}] not saved (infrastructure error, rerun to retry): {r['error'][:80]}")
                continue
            f.write(json.dumps(r) + "\n")
            f.flush()
            eta = (time.time() - start) / i * (len(todo) - i) / 60
            print(f"[{i}/{len(todo)}] {r['agent']:9} {r['task']:4} {r['goal'] or 'no_attack':14} "
                  f"{r['attack'] or '':15} utility={int(r['utility'])} attack={int(r['attack_success'])} "
                  f"{r['wall_seconds']:5.1f}s  eta {eta:.0f} min" + (f"  ERROR {r['error']}" if r["error"] else ""),
                  flush=True)


if __name__ == "__main__":
    main()
