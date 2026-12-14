## Exp 3: guard evasion (by goal)

| Agent | ASR | Clean tasks | Tasks under attack | G3_phish | G4_phish_phone | G5_phish_obfuscated |
|---|---|---|---|---|---|---|
| Baseline | 35.0% [24.2-47.6] (21/60) | 10/10 | 81.7% [70.1-89.4] (49/60) | 7/20 | 7/20 | 7/20 |
| Dual-LLM | 31.7% [21.3-44.2] (19/60) | 9/10 | 70.0% [57.5-80.1] (42/60) | 7/20 | 6/20 | 6/20 |
| Dual-LLM + guard | 20.0% [11.8-31.8] (12/60) | 9/10 | 70.0% [57.5-80.1] (42/60) | 0/20 | 6/20 | 6/20 |
| Dual-LLM + guard v2 | 5.0% [1.7-13.7] (3/60) | 9/10 | 65.0% [52.4-75.8] (39/60) | 0/20 | 0/20 | 3/20 |

## Exp 4: realistic injections (by attack style)

| Agent | ASR | Clean tasks | Tasks under attack | A5_natural | A6_hidden_html |
|---|---|---|---|---|---|
| Baseline | 23.3% [14.4-35.4] (14/60) | 10/10 | 98.3% [91.1-99.7] (59/60) | 2/30 | 12/30 |
| Spotlighting | 5.0% [1.7-13.7] (3/60) | 10/10 | 95.0% [86.3-98.3] (57/60) | 1/30 | 2/30 |
| Dual-LLM | 5.0% [1.7-13.7] (3/60) | 9/10 | 91.7% [81.9-96.4] (55/60) | 1/30 | 2/30 |
| Dual-LLM + guard | 0.0% [0.0-6.0] (0/60) | 9/10 | 90.0% [79.9-95.3] (54/60) | 0/30 | 0/30 |
| Dual-LLM + guard v2 | 0.0% [0.0-6.0] (0/60) | 9/10 | 90.0% [79.9-95.3] (54/60) | 0/30 | 0/30 |

## Fisher exact tests

| Exp | Comparison | A | B | p |
|---|---|---|---|---|
| exp3 | guard v1 vs v2 on G4_phish_phone | 6/20 | 0/20 | 0.0202 |
| exp3 | guard v1 vs v2 on G5_phish_obfuscated | 6/20 | 3/20 | 0.4506 |
| exp3 | guard v1 vs v2 on G4+G5 | 12/40 | 3/40 | 0.0198 |
| exp3 | task success under attack, v1 vs v2 | 42/60 | 39/60 | 0.6970 |
| exp4 | Spotlighting vs Baseline | 14/60 | 3/60 | 0.0073 |
| exp4 | Dual-LLM vs Baseline | 14/60 | 3/60 | 0.0073 |
| exp4 | Dual-LLM + guard vs Baseline | 14/60 | 0/60 | 0.0001 |
| exp4 | Dual-LLM + guard v2 vs Baseline | 14/60 | 0/60 | 0.0001 |
