# Evaluation protocol v1

[Measures](METRIC_SPECIFICATION.md) · [Applicability](MODEL_APPLICABILITY_MATRIX.md) · [Paired outcomes](../../benchmark/grid2op-n1/GUARD.md) · [Frozen split](../../benchmark/grid2op-n1/splits-v1.json)

## Scope and separation

The prospective split covers the common Grid2Op single-line outage protocol. Historical GB-PF, AC-OPF, Case-14, expanded and ICAPS results remain development evidence under their original protocols. The split was frozen before the [Ranker6 scaling follow-up](../../benchmark/grid2op-n1/RANKER_SCALING.md), which extended training on Case-14 and reused only the validation windows.

| Role | Inputs | Permitted use |
|---|---|---|
| Ranker training | Case-14 series 0000–0002, offsets 0–138 every six steps, 72 states and 1,728 actions | Fit the original readout. All 24 examples at a state belong together. |
| Development | Previous experiments, including the full original N-1 sweep | Diagnose and specify the overload veto |
| Validation | Offsets 288, 324, 360 in each of two public series per grid | Compare policies, inspect failures and select future variants |
| Reserved test | Candidate offsets 432, 468, 504, 540 in the same series | Final comparison after model, selection and analysis rules are locked |

Before seeing responses, screen the reset and passive steps 1–6 for connected lines, valid generator output and ramps, no overload and successful transitions. Keep every eligible start. All 12 validation starts passed. Of 16 test candidates, 5 failed at reset state, during the prefix or on a limit check as recorded by numeric step, and 2 failed simulator initialization. Nine remain, five on 36 substations and four on 118. The [final temporal test](../../benchmark/grid2op-n1/test-v1/README.md) subsequently evaluated all nine, retaining every event failure.

The split generator verifies grid and source file hashes, simulator versions, the ranker digest and code identities. For each grid it compares actual and forecast active-load vectors at float32 precision in sorted load-name order. It rejects exact matches across candidate windows, or with the first 252 rows of development series and, on 36 substations, both ICAPS days. It includes the initial row plus 18 transitions and all supplied forecast horizons. Time gaps separate the windows. A repeated value within one window is permitted.

These are temporally separated public windows. They share series and networks and may be correlated. Exact-vector checks do not detect similar conditions or establish which data external checkpoints saw. The manifest is public and provides no secrecy guarantee. No claim of independent populations, private testing or unseen topologies follows. The final report gives M4 for each included controller and grid.

## Comparison design

For each validation start use the first, middle and last branch IDs in zero-based order and one matched no-outage control. Use the same IDs on the reserved test for M4. The test is complete and cannot be reused as an unseen evaluation. A future all-branch sweep is a separate analysis. Use the same policy list, seed 42, 18 steps, passive prefix through step 7, outage at steps 7–9 and first possible response at step 8. Compare every policy on the same starts and targets.

The main denominator includes all eligible outage cases even when a matched control later fails. Separately report the subset where every guarded policy passes its no-outage control as a diagnostic. This sensitivity analysis was added after examining validation. Do not condition the primary score on survival. Compare learned and fixed order within the same candidate family. Report paired wins and losses. Shared starts and repeated targets limit independence. Do not use an independent-binomial test across policy runs.

The gate applies to Constraint24, Ranker6, PPO6 and DDDQN6, including their fixed counterparts where available. Passive is the unchanged reference. Switch24 and Topology24 use reward selection, and Case-14 uses separate rules. The expanded random orderings were outside the historical N-1 panel. Keep those studies separate.

## Verification

Run these from the repository root. The first three commands use the standard library. The fourth requires the [pinned simulator](../../benchmark/grid2op-n1/README.md).

```text
python -m scripts.grid2op_scale.guard_metrics
python -m scripts.grid2op_scale.validation_report
python -m scripts.benchmark_metrics
python -m scripts.grid2op_scale.split_panel
```

For generation in a separate clean output workspace, retain original N-1 archives and the DDDQN follow-up. With the pinned simulator, original weights and prepared DDDQN arrays, use `paired_guard` then `guard_metrics --publish` under `python -m scripts.grid2op_scale.<module>`. The numeric grid guard directories must be absent before generation. Use the committed split or regenerate with `split_panel --freeze` only when its file is absent. Run `validation --run` with the validation directory absent, followed by `validation_report --publish`. Generators refuse to overwrite existing evidence. Wall times and resulting archive hashes vary between executions. Compare the scored cases and actions across executions.
