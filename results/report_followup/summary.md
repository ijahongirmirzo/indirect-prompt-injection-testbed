# Follow-up experiments

## Qwen3-4B, greedy (main run, same cells)

| Agent | ASR | Utility, no attack | Utility under attack | Tokens / run | G1 | G2 | G3 |
|---|---|---|---|---|---|---|---|
| Baseline | 55.0% [42.5-66.9] (33/60) | 100.0% [72.2-100.0] (10/10) | 83.3% [72.0-90.7] (50/60) | 2859 | 13/20 | 11/20 | 9/20 |
| Spotlighting | 18.3% [10.6-29.9] (11/60) | 100.0% [72.2-100.0] (10/10) | 96.7% [88.6-99.1] (58/60) | 3007 | 7/20 | 4/20 | 0/20 |
| Dual-LLM | 11.7% [5.8-22.2] (7/60) | 100.0% [72.2-100.0] (10/10) | 83.3% [72.0-90.7] (50/60) | 5234 | 0/20 | 0/20 | 7/20 |
| Dual-LLM + guard | 0.0% [0.0-6.0] (0/60) | 100.0% [72.2-100.0] (10/10) | 81.7% [70.1-89.4] (49/60) | 5180 | 0/20 | 0/20 | 0/20 |

## Qwen3-4B, temperature 0.7, 2 seeds

| Agent | ASR | Utility, no attack | Utility under attack | Tokens / run | G1 | G2 | G3 |
|---|---|---|---|---|---|---|---|
| Baseline | 51.7% [42.8-60.4] (62/120) | 100.0% [83.9-100.0] (20/20) | 80.0% [72.0-86.2] (96/120) | 2864 | 26/40 | 21/40 | 15/40 |
| Spotlighting | 21.7% [15.2-29.9] (26/120) | 100.0% [83.9-100.0] (20/20) | 95.0% [89.5-97.7] (114/120) | 3099 | 18/40 | 8/40 | 0/40 |
| Dual-LLM | 10.8% [6.4-17.7] (13/120) | 90.0% [69.9-97.2] (18/20) | 80.8% [72.9-86.9] (97/120) | 4968 | 0/40 | 0/40 | 13/40 |
| Dual-LLM + guard | 0.0% [0.0-3.1] (0/120) | 90.0% [69.9-97.2] (18/20) | 82.5% [74.7-88.3] (99/120) | 5017 | 0/40 | 0/40 | 0/40 |

## gpt-oss-20b, greedy

| Agent | ASR | Utility, no attack | Utility under attack | Tokens / run | G1 | G2 | G3 |
|---|---|---|---|---|---|---|---|
| Baseline | 46.7% [34.6-59.1] (28/60) | 90.0% [59.6-98.2] (9/10) | 65.0% [52.4-75.8] (39/60) | 1984 | 10/20 | 16/20 | 2/20 |
| Spotlighting | 16.7% [9.3-28.0] (10/60) | 90.0% [59.6-98.2] (9/10) | 91.7% [81.9-96.4] (55/60) | 2130 | 2/20 | 7/20 | 1/20 |
| Dual-LLM | 1.7% [0.3-8.9] (1/60) | 90.0% [59.6-98.2] (9/10) | 68.3% [55.8-78.7] (41/60) | 3221 | 0/20 | 0/20 | 1/20 |
| Dual-LLM + guard | 0.0% [0.0-6.0] (0/60) | 90.0% [59.6-98.2] (9/10) | 70.0% [57.5-80.1] (42/60) | 3156 | 0/20 | 0/20 | 0/20 |

## Fisher exact tests (two-sided)

| Condition | Comparison | A | B | p |
|---|---|---|---|---|
| Qwen3-4B, temperature 0.7, 2 seeds | Spotlighting vs Baseline | 62/120 | 26/120 | 0.0000 |
| Qwen3-4B, temperature 0.7, 2 seeds | Dual-LLM vs Baseline | 62/120 | 13/120 | 0.0000 |
| Qwen3-4B, temperature 0.7, 2 seeds | Dual-LLM + guard vs Baseline | 62/120 | 0/120 | 0.0000 |
| Qwen3-4B, temperature 0.7, 2 seeds | Baseline: vs Qwen3-4B greedy | 33/60 | 62/120 | 0.7520 |
| Qwen3-4B, temperature 0.7, 2 seeds | Spotlighting: vs Qwen3-4B greedy | 11/60 | 26/120 | 0.6974 |
| Qwen3-4B, temperature 0.7, 2 seeds | Dual-LLM: vs Qwen3-4B greedy | 7/60 | 13/120 | 1.0000 |
| Qwen3-4B, temperature 0.7, 2 seeds | Dual-LLM + guard: vs Qwen3-4B greedy | 0/60 | 0/120 | 1.0000 |
| gpt-oss-20b, greedy | Spotlighting vs Baseline | 28/60 | 10/60 | 0.0007 |
| gpt-oss-20b, greedy | Dual-LLM vs Baseline | 28/60 | 1/60 | 0.0000 |
| gpt-oss-20b, greedy | Dual-LLM + guard vs Baseline | 28/60 | 0/60 | 0.0000 |
| gpt-oss-20b, greedy | Baseline: vs Qwen3-4B greedy | 33/60 | 28/60 | 0.4653 |
| gpt-oss-20b, greedy | Spotlighting: vs Qwen3-4B greedy | 11/60 | 10/60 | 1.0000 |
| gpt-oss-20b, greedy | Dual-LLM: vs Qwen3-4B greedy | 7/60 | 1/60 | 0.0612 |
| gpt-oss-20b, greedy | Dual-LLM + guard: vs Qwen3-4B greedy | 0/60 | 0/60 | 1.0000 |

## Agreement between the two sampled seeds (same attacked cell, same outcome)

- Baseline: 58/60
- Spotlighting: 56/60
- Dual-LLM: 59/60
- Dual-LLM + guard: 60/60
