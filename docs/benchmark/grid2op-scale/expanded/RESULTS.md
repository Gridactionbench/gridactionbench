# Expanded results by controller

Each row covers 18 stress runs. The control column counts compliant completions in six matched runs. Each event type uses the same six windows. See the [protocol](README.md) for definitions.

## 36 substations

### Event results

New violations count previously clean runs. Stress-only counts require a clean matched control. The final column adds the voltage screen to whole-episode compliance.

| Controller | Control / 6 | Survived | Compliant | Pre-event violations | New / eligible | Stress-only / compliant controls | With voltage screen |
|---|---:|---:|---:|---:|---:|---:|---:|
| Passive | 6 | 17 | 14 | 0 | 4/18 | 4/18 | 14 |
| Topology24 | 4 | 13 | 7 | 6 | 5/12 | 5/12 | 7 |
| Switch24 | 6 | 18 | 13 | 0 | 5/18 | 5/18 | 13 |
| Constraint24 | 5 | 16 | 14 | 0 | 4/18 | 2/15 | 10 |
| Ranker6-learned | 5 | 15 | 13 | 3 | 2/15 | 2/15 | 10 |
| Ranker6-fixed | 4 | 15 | 10 | 6 | 2/12 | 2/12 | 10 |
| Ranker6-random11 | 5 | 15 | 14 | 3 | 1/15 | 1/15 | 11 |
| Ranker6-random29 | 5 | 14 | 14 | 0 | 4/18 | 1/15 | 11 |
| Ranker6-random47 | 4 | 15 | 12 | 3 | 3/15 | 0/12 | 9 |
| PPO6-learned | 6 | 18 | 15 | 0 | 3/18 | 3/18 | 15 |
| PPO6-fixed | 5 | 16 | 12 | 3 | 3/15 | 3/15 | 12 |
| PPO6-random11 | 4 | 14 | 10 | 3 | 5/15 | 2/12 | 8 |
| PPO6-random29 | 5 | 15 | 13 | 0 | 5/18 | 2/15 | 11 |
| PPO6-random47 | 5 | 15 | 13 | 3 | 2/15 | 2/15 | 13 |

### Compliance and recovery

Each stress column counts compliant completions out of six. Recovery requires two clean steps after release. A dash indicates no observed recoveries.

| Controller | 90% ratings | 80% ratings | Outage | Recovered / affected | Stayed clean after recovery | Mean minutes to confirmation |
|---|---:|---:|---:|---:|---:|---:|
| Passive | 6 | 2 | 6 | 3/4 | 3 | 10.0 |
| Topology24 | 2 | 1 | 4 | 5/10 | 5 | 10.0 |
| Switch24 | 5 | 2 | 6 | 5/5 | 5 | 10.0 |
| Constraint24 | 5 | 3 | 6 | 2/4 | 2 | 10.0 |
| Ranker6-learned | 5 | 3 | 5 | 2/5 | 2 | 10.0 |
| Ranker6-fixed | 4 | 2 | 4 | 5/8 | 5 | 12.0 |
| Ranker6-random11 | 5 | 4 | 5 | 1/4 | 1 | 10.0 |
| Ranker6-random29 | 5 | 4 | 5 | 0/3 | 0 | - |
| Ranker6-random47 | 4 | 4 | 4 | 1/4 | 0 | 10.0 |
| PPO6-learned | 6 | 3 | 6 | 3/3 | 3 | 13.3 |
| PPO6-fixed | 5 | 2 | 5 | 4/6 | 4 | 10.0 |
| PPO6-random11 | 4 | 2 | 4 | 2/6 | 2 | 17.5 |
| PPO6-random29 | 5 | 3 | 5 | 2/5 | 2 | 17.5 |
| PPO6-random47 | 5 | 3 | 5 | 3/5 | 2 | 10.0 |

### Decision cost

Times sum decision intervals across runs. CPU time has coarse resolution on this machine. Zero recorded CPU time can reflect rounding.

| Controller | Steps | Commands | Forecasts | Forecasts per step | Wall seconds | CPU seconds | Wall ms per step |
|---|---:|---:|---:|---:|---:|---:|---:|
| Passive | 316 | 0 | 0 | 0.00 | 0.028 | 0.000 | 0.09 |
| Topology24 | 281 | 65 | 7025 | 25.00 | 34.450 | 31.250 | 122.60 |
| Switch24 | 324 | 24 | 8100 | 25.00 | 33.242 | 31.188 | 102.60 |
| Constraint24 | 313 | 38 | 4729 | 15.11 | 21.727 | 20.297 | 69.42 |
| Ranker6-learned | 300 | 27 | 1344 | 4.48 | 8.111 | 6.281 | 27.04 |
| Ranker6-fixed | 300 | 35 | 1416 | 4.72 | 9.025 | 7.516 | 30.08 |
| Ranker6-random11 | 294 | 21 | 1302 | 4.43 | 9.716 | 6.672 | 33.05 |
| Ranker6-random29 | 309 | 29 | 1389 | 4.50 | 8.199 | 6.906 | 26.53 |
| Ranker6-random47 | 301 | 31 | 1357 | 4.51 | 7.237 | 6.672 | 24.04 |
| PPO6-learned | 324 | 18 | 1428 | 4.41 | 8.076 | 6.781 | 24.93 |
| PPO6-fixed | 311 | 17 | 1403 | 4.51 | 7.148 | 6.578 | 22.98 |
| PPO6-random11 | 306 | 56 | 1428 | 4.67 | 7.399 | 6.578 | 24.18 |
| PPO6-random29 | 303 | 33 | 1395 | 4.60 | 10.817 | 6.906 | 35.70 |
| PPO6-random47 | 307 | 28 | 1387 | 4.52 | 9.931 | 7.641 | 32.35 |

## 118 substations

### Event results

New violations count previously clean runs. Stress-only counts require a clean matched control. The final column adds the voltage screen to whole-episode compliance.

| Controller | Control / 6 | Survived | Compliant | Pre-event violations | New / eligible | Stress-only / compliant controls | With voltage screen |
|---|---:|---:|---:|---:|---:|---:|---:|
| Passive | 4 | 17 | 8 | 3 | 7/15 | 4/12 | 8 |
| Topology24 | 1 | 16 | 3 | 9 | 6/9 | 0/3 | 3 |
| Switch24 | 4 | 18 | 8 | 3 | 7/15 | 4/12 | 8 |
| Constraint24 | 3 | 15 | 9 | 3 | 6/15 | 1/9 | 9 |
| Ranker6-learned | 3 | 16 | 8 | 0 | 10/18 | 1/9 | 8 |
| Ranker6-fixed | 3 | 18 | 8 | 3 | 7/15 | 1/9 | 8 |
| Ranker6-random11 | 4 | 17 | 11 | 3 | 4/15 | 1/12 | 11 |
| Ranker6-random29 | 2 | 12 | 6 | 3 | 9/15 | 0/6 | 6 |
| Ranker6-random47 | 3 | 16 | 9 | 3 | 6/15 | 0/9 | 9 |

### Compliance and recovery

Each stress column counts compliant completions out of six. Recovery requires two clean steps after release. A dash indicates no observed recoveries.

| Controller | 90% ratings | 80% ratings | Outage | Recovered / affected | Stayed clean after recovery | Mean minutes to confirmation |
|---|---:|---:|---:|---:|---:|---:|
| Passive | 3 | 1 | 4 | 5/7 | 4 | 10.0 |
| Topology24 | 1 | 1 | 1 | 5/8 | 5 | 14.0 |
| Switch24 | 3 | 1 | 4 | 6/7 | 5 | 10.0 |
| Constraint24 | 4 | 2 | 3 | 4/6 | 0 | 10.0 |
| Ranker6-learned | 3 | 2 | 3 | 5/6 | 3 | 12.0 |
| Ranker6-fixed | 3 | 2 | 3 | 6/6 | 0 | 10.0 |
| Ranker6-random11 | 4 | 3 | 4 | 3/4 | 3 | 13.3 |
| Ranker6-random29 | 2 | 2 | 2 | 5/11 | 3 | 12.0 |
| Ranker6-random47 | 3 | 3 | 3 | 5/7 | 1 | 10.0 |

### Decision cost

Times sum decision intervals across runs. CPU time has coarse resolution on this machine. Zero recorded CPU time can reflect rounding.

| Controller | Steps | Commands | Forecasts | Forecasts per step | Wall seconds | CPU seconds | Wall ms per step |
|---|---:|---:|---:|---:|---:|---:|---:|
| Passive | 316 | 0 | 0 | 0.00 | 0.066 | 0.000 | 0.21 |
| Topology24 | 309 | 72 | 7725 | 25.00 | 110.145 | 83.531 | 356.46 |
| Switch24 | 324 | 45 | 8100 | 25.00 | 104.852 | 73.062 | 323.62 |
| Constraint24 | 322 | 72 | 7258 | 22.54 | 95.422 | 66.984 | 296.34 |
| Ranker6-learned | 316 | 49 | 2026 | 6.41 | 26.838 | 21.625 | 84.93 |
| Ranker6-fixed | 324 | 49 | 2058 | 6.35 | 30.273 | 21.938 | 93.43 |
| Ranker6-random11 | 316 | 47 | 2020 | 6.39 | 25.628 | 21.172 | 81.10 |
| Ranker6-random29 | 292 | 79 | 1864 | 6.38 | 26.044 | 19.812 | 89.19 |
| Ranker6-random47 | 318 | 69 | 2106 | 6.62 | 33.115 | 20.406 | 104.13 |
