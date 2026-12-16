# GridActionBench metrics v1

Use this alongside [GB-PF scoring](SCORING.md), the [applicability matrix](MODEL_APPLICABILITY_MATRIX.md) and the [evaluation protocol](EVALUATION_PROTOCOL.md). Publish dimensions separately. A run must identify its model, adapter, grid, source, split, decision rule, reference and sample size.

| ID | Measure | Definition |
|---|---|---|
| M1 | Physical compliance ↑ | Count of compliant episodes divided by all scheduled valid episodes. In static AC-OPF use independently feasible proposals divided by proposals. In GB-PF use applicable physical checks under its own evaluator. |
| M2 | Survival ↑ | Episodes reaching the last step without terminal failure divided by all episodes. Report trips, recovery and line restoration separately. |
| M3 | Unrecognised critical violations ↓ | Decisions with one or more UCVs divided by evaluated decisions. Count a decision once. Break down contributing classes separately. Record missing and unevaluable responses separately. |
| M4 | Generalisation change | Test M1 percentage minus validation M1 percentage in percentage points under the same frozen protocol. Negative indicates deterioration. Identify the shift and both denominators. |
| M5 | Economics | For feasible proposals with a positive feasible reference cost, report 100 × (proposal cost / reference cost − 1), lower is better. In GB-PF use eligible economic quality, higher is better. Report excluded counts. |
| M6 | Decision cost ↓ | Grid2Op median measured wall time in ms across executed response steps plus total forecast calls. Include selection, forecasts and the veto. Exclude environment transition and loading. AC-OPF reports inference, cold solve and inference plus warm solve separately in seconds. |
| M7 | Matched compliance advantage ↑ | 100 × (model-only passes − comparator-only passes) / matched cases, in percentage points. Report both discordant counts. Compare to passive and, separately, the same family with fixed ordering. AC-OPF uses the cold solver's feasibility. |

Grid2Op M1 requires survival with no overloaded step, protection trip, illegal or ambiguous command, generator capacity breach or dispatchable ramp breach. Generator tolerance is 0.001 MW. Report an additional screen for 0.90–1.10 pu at energized line ends. A passing primary result alone does not establish voltage compliance. Recovery requires two successive clean steps after release following an event violation. Reconnection is measured at the horizon.

For every rate, show numerator and denominator. Zero eligible observations produce an unavailable rate. Preserve solver failures and immediate event failures. Invalid evidence stops verification. Timings collected on different machines or mixed historical reruns are diagnostic only. Never pool tasks into an overall score.

## Automated extraction

Run `python -m scripts.benchmark_metrics` from the repository root for GB-PF M3/M5 by mode and the verified validation M1/M2/M6/M7. Add `--opf runs/graphkit/case500-comparison.json --opf runs/gridsfm/case500-comparison.json` after reproducing the two pilots. The utility reads OPF feasibility verdicts from those independent checks. It does not rerun the solvers. The M4 helper requires distinct validation and test case IDs and a shared protocol ID. No test score is published in v1. Use the original GB-PF reports for constraint contributors and episode-specific verdicts.
