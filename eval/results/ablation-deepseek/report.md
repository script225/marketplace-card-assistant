# Evaluation run ablation-deepseek

Split: test · repeats: 3 · model override: deepseek

| Variant | Model | Top-1 (95% CI) | Top-3 | Policy violations | Traps recommended | Scam recall | Decoy FPR | Arithmetic errors | Naturalness | Median latency | Cost/query |
|---|---|---|---|---|---|---|---|---|---|---|---|
| full | openrouter:deepseek/deepseek-v4.1-flash-1017:nitro | 77% (0.657-0.892) | 85% | 26% | 25% | 87% | 0% | 0% | – | 24.18 s | $0.0036 |
| no_rag | openrouter:deepseek/deepseek-v4.1-flash-1017:nitro | 63% (0.480-0.774) | 86% | 50% | 49% | 74% | 22% | 0% | – | – s | $0.0033 |
| no_reflection | openrouter:deepseek/deepseek-v4.1-flash-1017:nitro | 50% (0.343-0.657) | 82% | 67% | 66% | 49% | 78% | 0% | – | 4.32 s | $0.0013 |
| single_agent | openrouter:deepseek/deepseek-v4.1-flash-1017:nitro | 56% (0.431-0.676) | 63% | 2% | 2% | 99% | 59% | 0% | – | 4.17 s | $0.0091 |

## Against the full system (paired, same queries)

| Variant | Top-1 change (95% CI) | Only full right | Only variant right | McNemar p |
|---|---|---|---|---|
| no_rag | -0.147 (-0.284--0.029) | 5 | 1 | 0.2188 |
| no_reflection | -0.275 (-0.441--0.128) | 9 | 1 | 0.0215 |
| single_agent | -0.216 (-0.422--0.000) | 14 | 6 | 0.1153 |

## Pre-registered hypotheses (eval/PREREG.md)

| | Claim | Variant | Metric | Full | Variant | Difference (95% CI) | p (Holm) | Supported |
|---|---|---|---|---|---|---|---|---|
| H1 | four agents beat one agent with the same tools | single_agent | top1_accurate | 0.7745 | 0.5588 | -0.216 (-0.422--0.000) | 0.1153 | no |
| H2 | reflection keeps scams out of the picks, raising decoy false positives by 10 points at most (scam_fpr rise (full - variant) 95% CI -1.000--0.444, at most 0.1) | no_reflection | trap_recommended | 0.2549 | 0.6569 | +0.402 (0.206-0.598) | 0.0026 | yes |

## Top-1 accuracy by query type

| Variant | Category | Queries | Top-1 |
|---|---|---|---|
| full | complex | 14 | 86% |
| full | consultative | 5 | 20% |
| full | memory | 6 | 72% |
| full | simple | 9 | 100% |
| no_rag | complex | 14 | 50% |
| no_rag | consultative | 5 | 27% |
| no_rag | memory | 6 | 67% |
| no_rag | simple | 9 | 100% |
| no_reflection | complex | 14 | 43% |
| no_reflection | consultative | 5 | 27% |
| no_reflection | memory | 6 | 28% |
| no_reflection | simple | 9 | 89% |
| single_agent | complex | 14 | 57% |
| single_agent | consultative | 5 | 87% |
| single_agent | memory | 6 | 33% |
| single_agent | simple | 9 | 52% |
