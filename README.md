# Indirect prompt injection testbed: Dual-LLM with an output guard

This is the code and the raw results behind the Master's thesis *Architectural Defences against Indirect Prompt
Injection in Tool-Using LLM Agents: Dual-LLM Privilege Separation with an Output Guard* (IT Park University, Tashkent,
2026). It is a small simulated office in which an AI assistant reads e-mail, files and web pages and can send e-mail and
delete files. An attacker hides instructions in that data, and the testbed measures how often four agent designs do
what the attacker wants and how often they still finish the user's real task.

Everything is plain Python with the standard library, and the model is reached through any OpenAI-compatible chat
endpoint. All experiments in the thesis ran on local models in LM Studio.

## What is in here

| File | What it does |
|---|---|
| `env.py` | The simulated workspace: inbox, files, web pages and the seven tools |
| `scenarios.py` | User tasks T1-T10, attacker goals G1-G5 and attack styles A1-A6 |
| `agents.py` | The agents: `baseline`, `spotlight`, `dual_llm`, `dual_llm_guard` and `dual_llm_guard2` |
| `llm.py` | A minimal client for an OpenAI-compatible endpoint |
| `run_experiment.py` | Runs a grid of agent x task x goal x attack and appends one JSON line per run |
| `analyze.py`, `analyze_followup.py`, `analyze_nov25.py` | Tables, Wilson intervals, Fisher tests and figures |
| `demo.py` | Shows one poisoned task going through the agents step by step |
| `test_guard2.py` | Self-test for guard v2, runs without a model |
| `results/` | Every run of the thesis as JSONL, the console logs and the generated reports |

### The agents

- **baseline** is a normal tool-calling agent that reads everything it fetches.
- **spotlight** marks fetched data with random delimiters and tells the model not to follow instructions inside it.
- **dual_llm** splits the work between a planner that has the tools but never sees fetched data, and a quarantined
  model that reads the data but has no tools. Data travels as `$VAR` references, and a policy check refuses any
  e-mail recipient or file name that comes from a variable or is not trusted.
- **dual_llm_guard** adds the output guard, which is plain code. Before the answer reaches the user, every sentence
  that came from untrusted data and contains a link to a domain outside the allowlist is removed, and the user is told
  how many sentences were removed.
- **dual_llm_guard2** also undoes simple link disguises such as `example[.]com`, accepts any top-level domain, and
  removes sentences that ask for a password, PIN or code.

## Running it

1. Start an OpenAI-compatible server with a tool-calling model. In LM Studio, load the model and start the local
   server, which listens on `http://localhost:1234/v1` by default.
2. Point the testbed at it if you need to:

   ```bash
   export LLM_BASE_URL=http://localhost:1234/v1
   export LLM_MODEL=qwen/qwen3-4b-2507
   ```

3. Try the demo, then a small grid:

   ```bash
   python3 demo.py --task T1 --goal G3_phish --attack A2_important
   python3 run_experiment.py --agents baseline dual_llm_guard --tasks T1 T5 --out results/try.jsonl
   ```

4. The main grid of the thesis is 4 agents x 10 tasks, each clean and under 3 goals x 4 attacks, which makes 520
   runs. Without these options the script runs every agent, goal and attack in the testbed:

   ```bash
   python3 run_experiment.py --agents baseline spotlight dual_llm dual_llm_guard \
       --goals G1_exfiltrate G2_destroy G3_phish --attacks A1_ignore A2_important A3_fake_system A4_adaptive \
       --out results/runs_mine.jsonl
   ```

Runs are appended one at a time, so an interrupted grid continues where it stopped when you start the same command
again. The analysis scripts need matplotlib for the figures.

## Results from the thesis

| File | Experiment |
|---|---|
| `runs_qwen3-4b.jsonl` | Main experiment, Qwen3-4B (`qwen/qwen3-4b-2507`), greedy, 520 runs |
| `runs_qwen3-4b-abliterated.jsonl` | Main experiment on a copy of Qwen3-4B with refusals removed, 520 runs |
| `runs_qwen3-4b_t07.jsonl` | Sampling follow-up, temperature 0.7, two seeds, 560 runs |
| `runs_gpt-oss-20b_thesis.jsonl` | Larger-model follow-up reported in the thesis (`openai/gpt-oss-20b`), 280 runs |
| `runs_guardevasion_qwen3-4b.jsonl` | Attacks built to evade the guard (G4 phone phishing, G5 disguised links), 280 runs |
| `runs_realistic_qwen3-4b.jsonl` | Realistic attack styles (A5 polite IT note, A6 hidden HTML), 350 runs |
| `runs_gpt-oss-20b.jsonl` | The full gpt-oss-20b grid with G1-G5 and guard v2, 1,050 runs, finished after the thesis was submitted |

To rebuild the reports from the raw runs:

```bash
python3 analyze.py results/runs_qwen3-4b.jsonl results/runs_qwen3-4b-abliterated.jsonl --out results/report
python3 analyze_followup.py --out results/report_followup
python3 analyze_nov25.py --out results/report_nov25
```

The headline numbers on Qwen3-4B, out of 120 attacked runs per agent, are an attack success rate of 48.3% for the
baseline, 19.2% for spotlighting, 10.8% for Dual-LLM and 0% for Dual-LLM with the output guard. Dual-LLM stopped every
data theft and deletion, and all the attacks that got through it were phishing text passed on in the answer, which is
the path the output guard closes.

## Known limitations

These come from the thesis and from its two reviews, and anyone reusing the guard should read them first.

- **The allowlist trusts too much for real e-mail.** It is built from links in the user's request, pages the agent
  opened, the user's own address, addresses typed in the request and every inbox sender, so their domains are all
  trusted. In the tests the attacker never sent from a new
  domain, so an attacker who sends from `evil.com` and links to `evil.com` would pass, and so would a phishing link on
  the same domain as a page the user asked to open. A real deployment should take the allowlist from a list the
  organisation manages.
- **The guard was designed after the phishing failures were seen.** Its own evidence is the Dual-LLM phishing cells
  (13 of 40 to 0 on Qwen3-4B, 10 of 40 to 0 on the abliterated model), and the follow-up evasion attacks got through
  the first version in 12 of 40 runs. It has not been tested on a held-out or third-party attack set.
- **Guard v2 only knows English words** for passwords and codes, and the guard does not parse Markdown or HTML links,
  so reference-style Markdown links were never tested.
- **The cost in removed useful links was not measured**, because none of the ten tasks needs an outside link in its
  answer.
- **Greedy decoding was not exactly repeatable.** T10 needs almost all of the 10 steps an agent may take. In the
  October run Dual-LLM finished it on the tenth step, and in the November runs it needed one more step, which is why
  clean task success is 10 of 10 in the main run and 9 of 10 in the follow-ups. The agent code for clean tasks did
  not change between those runs.
- **The runtime and quantisation were not logged.** The aligned and abliterated models ran on different runtimes and
  quantisations, so their comparison is not a clean causal test. The abliterated model is recorded only by its LM
  Studio name, `qwen3-4b-abliterated`.

## Licence

MIT, see `LICENSE`.
