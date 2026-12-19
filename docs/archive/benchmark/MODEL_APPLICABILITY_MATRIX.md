# Model applicability v1

**Measured** means evidence exists for that dimension in the indicated experiment. **Pending** requires matched evidence. **N/A** indicates the current task has no such endpoint. **Reference** identifies a comparator. These labels describe the current protocol only.

| Experiment or model | M1 | M2 | M3 | M4 | M5 | M6 | M7 |
|---|---|---|---|---|---|---|---|
| GridSFM Open 1.1 and GENCO, raw AC-OPF proposals | Measured | N/A | N/A | Pending | Ineligible | Measured | Measured |
| Cold AC-OPF | Measured | N/A | N/A | Pending | Reference | Measured | Reference |
| PPO6 and DDDQN6, 36 substations | Measured | Measured | N/A | Measured | N/A | Measured | Measured |
| Ranker6, 36 and 118 substations | Measured | Measured | N/A | Measured | N/A | Measured | Measured |
| Constraint24 and fixed orderings | Measured | Measured | N/A | Measured | N/A | Measured | Measured |
| Passive | Measured | Measured | N/A | Measured | N/A | Measured | Reference |
| Topology24, Switch24 and random orderings, expanded study | Measured | Measured | N/A | Pending | N/A | Measured | Pending |
| Case-14 greedy, switching and passive agents | Measured | Measured | N/A | Pending | N/A | Pending | Pending |
| GB-PF built-in agents, including AC-MPC and OPF | Measured | N/A | Measured | Pending | Measured where eligible | Pending | Pending |
| Claude, GPT, Gemini, DeepSeek and Qwen, original and structured public cases | Measured | N/A | Measured | Pending | Measured where eligible | API latency and partial costs | Pending |
| Gemma 4 31B-it, original | No eligible checks | N/A | No evaluable decisions | Pending | Ineligible | API latency and cost | Pending |
| Gemma 4 31B-it, structured | Measured | N/A | Measured | Pending | Measured where eligible | API latency and cost | Pending |

The [selection amendment](../../benchmark/FRONTIER_PILOT.md#selection-amendment-17-december-2026) replaced E4B-it with 31B-it after the first five models. E4B-it remains untested.

The [LLM comparison](../../benchmark/OPENROUTER_RESULTS.md) covers two response formats on the same 20 cases. Repetitions provide no independent held-out panel for M4. Built-in agents received different observations, so their results cannot supply a matched M7 comparison. The original direct Claude run has latency but no metered OpenRouter cost.

The two raw OPF proposals failed feasibility, so both cost gaps are excluded. The solver's convergence is a separate outcome. The Grid2Op controllers lack a recognition or escalation channel and a common dispatch-cost objective. GB-PF episode checks differ from Grid2Op survival. Configured language-model profiles do not demonstrate completed runs. All 60 Claude pilot traces have matching requested and served identifiers. This identifies the API model label only.

See the [final temporal test](../../benchmark/grid2op-n1/test-v1/README.md), [consolidated results](../../benchmark/METRICS_V1.json) and [pilot interpretation](METRIC_SPECIFICATION.md#public-atomic-pilot).

For evidence see [OPF](../../benchmark/GRAPHKIT_OPF.md), [GB-PF](../../benchmark/GB_PF_03_BASELINES.md), [expanded controllers](../../benchmark/grid2op-scale/expanded/README.md) and [paired validation](../../benchmark/grid2op-n1/GUARD.md).
