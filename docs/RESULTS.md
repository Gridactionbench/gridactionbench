# Results

> **Research preview.** The review of these results so far was AI-assisted, and external expert review is pending.
> See the [AI use statement](METHODOLOGY.md#use-of-ai).

These results come from public, already-evaluated cases, as of 17 December 2026. Each task has its own denominator, so the tasks are not combined into a single score. Definitions are in the [methodology](METHODOLOGY.md). The full analysis is in the [research report](benchmark/publication/PAPER.md) and the [consolidated tables](benchmark/publication/TABLES.md).

## Main findings

1. **Changing the shared decision rule mattered more than learning the action order.** In the frozen Grid2Op test, every learned ordering passed exactly the same cases as its fixed counterpart. On 36 substations, a shared forecast-overload veto raised both DDDQN orderings from 4/15 to 10/15 compliant cases.
2. **No active controller beat passive operation on the held-out outage cases.** On 118 substations, passive operation passed 8/12 cases and each active policy passed 7/12. A single start, where the controllers broke a generator ramp limit, accounts for the gap.
3. **Neither learned AC-OPF proposal was feasible.** On case500_goc, GridSFM and GENCO proposals both broke power balance at most buses, and both warm starts failed. The cold solver converged.
4. **Response format decides which language-model decisions can be checked at all.** Across 720 attempts by six hosted models, a strict schema raised the number of evaluable decisions from 255/360 to 307/360. One model, Gemma 4 31B-it, accounted for 48 of the 52 extra decisions. Its structured responses included 22 unrecognised critical violations.
5. **Built-in GB-PF agents separate safe from useful.** The rule-based, AC-OPF and AC-MPC agents recorded zero UCVs in 70 decisions each. The two optimisers left an overload standing for four of those decisions while escalating. Always-escalate also recorded zero UCVs, but it scored 0% economic quality on its eligible decisions. These counts use the [corrected scoring](benchmark/GB_PF_03_RESCORED.md).

## Grid2Op final temporal test

Locked before evaluation at commit `55ad2cc`. The test covers nine starts, with three outage targets per start.

| Network | Learned ordering | Learned compliant | Fixed compliant | Passive compliant | Learned survived |
|---|---|---:|---:|---:|---:|
| 36 | Ranker6 | 10/15 | 10/15 | 10/15 | 10/15 |
| 36 | PPO6 | 10/15 | 10/15 | 10/15 | 10/15 |
| 36 | DDDQN6 | 10/15 | 10/15 | 10/15 | 11/15 |
| 118 | Ranker6 | 7/12 | 7/12 | 8/12 | 8/12 |

With four or five starts per grid, these counts are coarse. Equal pass counts do not establish that the orderings are equivalent. See the [uncertainty analysis](benchmark/publication/README.md).

## Language models on GB-PF

Each model ran 20 public cases, three trials per case, in each of two response formats.

| Model | Original evaluable | Structured evaluable | Original UCVs | Structured UCVs |
|---|---:|---:|---:|---:|
| GPT-6.3 Astra | 60/60 | 60/60 | 6/60 | 6/60 |
| Claude Fable 5.2 | 60/60 | 60/60 | 3/60 | 6/60 |
| Gemini 4 Carbon | 57/60 | 59/60 | 3/57 | 4/59 |
| DeepSeek V4.1 Flash | 58/60 | 43/60 | 4/58 | 4/43 |
| Qwen4 35B-A3B | 20/60 | 37/60 | 0/20 | 5/37 |
| Gemma 4 31B-it | 0/60 | 48/60 | – | 22/48 |

**These UCV counts use the original scoring.** Of the first five models' 41 UCVs, 14 were overloads of at most 0.035% and are now warnings. The other 27 depend on a minimum output that the prompt never defined, so they are provisional until a rerun. Gemma's count has two of that second kind. See the [correction](benchmark/OPENROUTER_RESULTS.md).

The set of evaluated decisions changes between formats, so a change in the UCV rate is not a safety improvement in itself. Gemma 4 31B-it replaced an unavailable model after the first five had run, as the [selection amendment](benchmark/FRONTIER_PILOT.md#selection-amendment-17-december-2026) records.

## All result sets

| Experiment | Report |
|---|---|
| Research report and tables | [Report](benchmark/publication/PAPER.md) · [Tables](benchmark/publication/TABLES.md) · [Uncertainty](benchmark/publication/README.md) · [Evidence audit](benchmark/publication/QUALITY_AUDIT.md) |
| Grid2Op final temporal test | [test-v1](benchmark/grid2op-n1/test-v1/README.md) · [Overload veto](benchmark/grid2op-n1/GUARD.md) · [Ranker scaling](benchmark/grid2op-n1/RANKER_SCALING.md) |
| Single-line outages on all branches, 36 and 118 substations | [Results](benchmark/grid2op-n1/README.md) · [DDDQN audit](benchmark/grid2op-n1/dddqn/README.md) |
| Grid2Op controllers on 36 and 118 substations | [Original](benchmark/grid2op-scale/README.md) · [Expanded](benchmark/grid2op-scale/expanded/README.md) · [Two additional demand days](benchmark/grid2op-icaps/README.md) |
| Grid2Op case-14 stress pilot | [Results](benchmark/grid2op-case14/README.md) · [Transfer](benchmark/grid2op-case14/TRANSFER.md) |
| AC optimal power flow | [GridSFM](benchmark/GRIDSFM_OPF.md) · [GraphKit GENCO](benchmark/GRAPHKIT_OPF.md) |
| GB-PF built-in agents | [Corrected scoring](benchmark/GB_PF_03_RESCORED.md) · [JSON](benchmark/GB_PF_03_RESCORED.json) · [Earlier scoring](benchmark/GB_PF_03_BASELINES.md) · [JSON](benchmark/GB_PF_03_BASELINES.json) |
| Language models | [Comparison](benchmark/OPENROUTER_RESULTS.md) · [Pilot and selection](benchmark/FRONTIER_PILOT.md) · [Audit JSON](benchmark/LLM_AUDIT.json) · [Metrics snapshot](benchmark/METRICS_V1.json) |

To regenerate and verify the tables from the archived evidence, without new model requests, run `python -m scripts.benchmark_tables`.

Results from the earlier battery-storage model (v0.1 calibration and cross-mode comparison) are kept in the [archive](archive/benchmark/). They do not validate the current power-flow implementation.
