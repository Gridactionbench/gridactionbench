# Single-line outage results

[Protocol and definitions](README.md)

## 36 substations

Each policy faced 118 outages. [Trace hashes, controls and per-line outcomes](36/summary.json)

| Policy | Survived | Complied | With voltage | Survival gains / losses | Compliance gains / losses |
|---|---:|---:|---:|---:|---:|
| Passive | 90 | 84 | 83 | 0 / 0 | 0 / 0 |
| Constraint24 | 86 | 72 | 69 | 5 / 9 | 0 / 12 |
| Ranker6-fixed | 88 | 79 | 78 | 3 / 5 | 0 / 5 |
| Ranker6-learned | 94 | 83 | 82 | 6 / 2 | 0 / 1 |
| PPO6-fixed | 94 | 82 | 81 | 4 / 0 | 0 / 2 |
| PPO6-learned | 99 | 82 | 81 | 10 / 1 | 0 / 2 |

| Policy | Clean controls / 2 | Outage-only violations | Control-only violations | Runs with trips | Two or more trips | Recovered / needed | Stayed clean | Restored |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Passive | 2 | 34 | 0 | 32 | 24 | 5 / 34 | 5 | 0 |
| Constraint24 | 2 | 46 | 0 | 32 | 26 | 15 / 34 | 9 | 0 |
| Ranker6-fixed | 2 | 39 | 0 | 30 | 24 | 13 / 34 | 6 | 0 |
| Ranker6-learned | 2 | 35 | 0 | 24 | 16 | 12 / 34 | 11 | 0 |
| PPO6-fixed | 2 | 36 | 0 | 29 | 22 | 9 / 34 | 9 | 0 |
| PPO6-learned | 2 | 36 | 0 | 19 | 14 | 16 / 34 | 14 | 0 |

| Policy | Response steps | Forecast calls | Median ms | 95th percentile ms |
|---|---:|---:|---:|---:|
| Passive | 1086 | 0 | 0.05 | 0.12 |
| Constraint24 | 1155 | 20451 | 76.68 | 147.72 |
| Ranker6-fixed | 1152 | 5952 | 22.40 | 45.77 |
| Ranker6-learned | 1129 | 5695 | 22.54 | 44.27 |
| PPO6-fixed | 1108 | 5620 | 19.76 | 41.65 |
| PPO6-learned | 1162 | 5836 | 20.83 | 42.19 |

## 118 substations

Each policy faced 372 outages. [Trace hashes, controls and per-line outcomes](118/summary.json)

| Policy | Survived | Complied | With voltage | Survival gains / losses | Compliance gains / losses |
|---|---:|---:|---:|---:|---:|
| Passive | 340 | 298 | 298 | 0 / 0 | 0 / 0 |
| Constraint24 | 336 | 211 | 211 | 1 / 5 | 7 / 94 |
| Ranker6-fixed | 335 | 283 | 282 | 0 / 5 | 8 / 23 |
| Ranker6-learned | 337 | 287 | 287 | 1 / 4 | 6 / 17 |

| Policy | Clean controls / 2 | Outage-only violations | Control-only violations | Runs with trips | Two or more trips | Recovered / needed | Stayed clean | Restored |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Passive | 2 | 74 | 0 | 49 | 15 | 28 / 59 | 23 | 0 |
| Constraint24 | 1 | 26 | 51 | 21 | 13 | 25 / 59 | 15 | 0 |
| Ranker6-fixed | 2 | 89 | 0 | 24 | 13 | 24 / 58 | 21 | 0 |
| Ranker6-learned | 2 | 85 | 0 | 29 | 14 | 23 / 58 | 21 | 0 |

| Policy | Response steps | Forecast calls | Median ms | 95th percentile ms |
|---|---:|---:|---:|---:|
| Passive | 3806 | 0 | 0.12 | 0.23 |
| Constraint24 | 3790 | 94750 | 192.55 | 376.90 |
| Ranker6-fixed | 3793 | 26551 | 63.66 | 119.89 |
| Ranker6-learned | 3795 | 26565 | 64.76 | 121.57 |
