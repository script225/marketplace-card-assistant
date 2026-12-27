# Evaluation run ablation-argon

Split: test · repeats: 3 · model override: none

| Variant | Model | Top-1 (95% CI) | Top-3 | Policy violations | Traps recommended | Scam recall | Decoy FPR | Arithmetic errors | Naturalness | Median latency | Cost/query |
|---|---|---|---|---|---|---|---|---|---|---|---|
| no_rag | gemini-4-argon | 72% (0.559-0.863) | 97% | 47% | 47% | 75% | 22% | 0% | – | – s | $0.0108 |
| full | gemini-4-argon | 80% (0.667-0.922) | 97% | 26% | 26% | 86% | 11% | 0% | – | 36.43 s | $0.0142 |
| no_reflection | gemini-4-argon | 60% (0.431-0.755) | 92% | 67% | 67% | 48% | 78% | 0% | – | 19.74 s | $0.0074 |
| single_agent | gemini-4-argon | 83% (0.706-0.941) | 96% | 0% | 0% | 100% | 26% | 0% | – | 7.68 s | $0.0781 |

## Against the full system (paired, same queries)

| Variant | Top-1 change (95% CI) | Only full right | Only variant right | McNemar p |
|---|---|---|---|---|
| no_rag | -0.088 (-0.206-0.000) | 3 | 0 | 0.25 |
| no_reflection | -0.206 (-0.382--0.059) | 8 | 1 | 0.0391 |
| single_agent | +0.029 (-0.137-0.196) | 3 | 5 | 0.7266 |

## Pre-registered hypotheses (eval/PREREG.md)

| | Claim | Variant | Metric | Full | Variant | Difference (95% CI) | p (Holm) | Supported |
|---|---|---|---|---|---|---|---|---|
| H1 | four agents beat one agent with the same tools | single_agent | top1_accurate | 0.8039 | 0.8333 | +0.029 (-0.137-0.196) | 0.7266 | no |
| H2 | reflection keeps scams out of the picks, raising decoy false positives by 10 points at most (scam_fpr rise (full - variant) 95% CI -1.000--0.333, at most 0.1) | no_reflection | trap_recommended | 0.2647 | 0.6667 | +0.402 (0.216-0.588) | 0.001 | yes |

## Top-1 accuracy by query type

| Variant | Category | Queries | Top-1 |
|---|---|---|---|
| no_rag | complex | 14 | 50% |
| no_rag | consultative | 5 | 100% |
| no_rag | memory | 6 | 56% |
| no_rag | simple | 9 | 100% |
| full | complex | 14 | 71% |
| full | consultative | 5 | 100% |
| full | memory | 6 | 56% |
| full | simple | 9 | 100% |
| no_reflection | complex | 14 | 43% |
| no_reflection | consultative | 5 | 100% |
| no_reflection | memory | 6 | 22% |
| no_reflection | simple | 9 | 89% |
| single_agent | complex | 14 | 86% |
| single_agent | consultative | 5 | 100% |
| single_agent | memory | 6 | 78% |
| single_agent | simple | 9 | 74% |
