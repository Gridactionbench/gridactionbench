# Ranker6 training-data scaling

[Training audit](ranker-scaling/training.json) · [Fitted models](ranker-scaling/models.json) · [Per-case results](ranker-scaling/summary.json) · [Validation protocol](../../METHODOLOGY.md#evaluation-design)

**Increasing the training set from 1,728 to 864,000 examples produced no additional compliant validation cases against the same-seed small model.** Retain S-42 as the reference for final testing. This result applies to the tested load redistributions, architecture and decision rule. It cannot establish whether more independently collected profiles would help.

## Results

Each cell lists counts out of 18 in seed order **42 / 11 / 29**. The 432 outage and 144 control trajectories share 12 starts. All 576 trajectories were replayed with prediction checks. Nine starts were held back for the subsequent [final temporal test](test-v1/README.md).

| Budget | 36 compliant | 36 survived | 118 compliant | 118 survived |
|---|---|---|---|---|
| S | 12 / 12 / 12 | 14 / 13 / 15 | 11 / 11 / 9 | 12 / 12 / 12 |
| M | 12 / 12 / 12 | 14 / 13 / 16 | 11 / 10 / 9 | 12 / 12 / 12 |
| L | 12 / 12 / 12 | 14 / 13 / 16 | 11 / 10 / 8 | 12 / 11 / 13 |
| XL | 12 / 12 / 12 | 14 / 13 / 16 | 11 / 10 / 8 | 12 / 11 / 13 |

On 36 substations, every fit passed the same 12 cases as passive and fixed ordering. Relative to S, XL changed at least one shortlist in all 18 cases for each seed. The executed command changed in only 3, 5 and 2 cases respectively. The shared decision rule often chose the same command from different shortlists.

On 118 substations, passive passed 8/18 and fixed ordering 10/18. Relative to S, XL lost one case for seeds 11 and 29. Both losses occurred on the same target, branch 93 in series 0 at offset 288. The no-outage controls for both sizes also violated a constraint there. Across all budgets the learned controllers passed 5, 5 and 4 of six no-outage controls by seed. Restricting to starts where all rankers, passive and fixed passed their controls leaves four starts. Every method passed 8/12 on that subset. This is a descriptive sensitivity check.

## Training design

| Budget | Case-14 states | Augmented states included | Candidate examples per fit |
|---|---:|---:|---:|
| S | 72 | 0 | 1,728 |
| M | 720 | 0 | 17,280 |
| L | 7,200 | 6,480 | 172,800 |
| XL | 36,000 | 35,280 | 864,000 |

Each budget contains the previous budget. Each state contributes 24 candidate actions. All models have eight input features, 64 frozen random tanh units and a ridge readout with penalty 0.1. The model size stays fixed. Seeds 42, 11 and 29 change only the random features. Within each seed the weights and biases are shared across budgets. Each fit estimates feature means and scales from its training rows. The seed-42 S model must reproduce the original saved parameters exactly.

S uses the original three Case-14 sandbox series, sampling offsets 0 through 138 every six steps. M uses offsets 0 through 239 in each series. For L and XL, add respectively 9 and 49 deterministic redistributions of those same 720 states. Each variant draws one factor per load and series, uniform from 0.90 to 1.10 before renormalization. For every timestamp, rescale each active and reactive demand vector to preserve its original sum, separately for actuals and forecasts. Keep generation schedules unchanged and rerun the simulator. Inputs are synthetic. The two largest budgets have 90% and 98% augmented states. These do not constitute additional independent days.

A candidate receives cost 1 for failure, illegality, ambiguity or an unplanned trip. Otherwise the label is the change in forecast peak loading versus doing nothing, capped above at 1. Lower is better. Each state uses a fresh no-action forecast and a passive transition to the next state. The training audit records hashes of the feature-label and demand arrays, the number of distinct example rows, maximum penalties and improvements. The fit rejects duplicate active-load vectors and checks aggregate MW against the original within 0.0001 MW at simulator precision.

## Paired validation

Use only the twelve validation starts, with the original three branch targets per grid and a no-outage control at each start. Hold the shared veto, six-candidate budget and episode length fixed. Every model sees 18 outages and six controls per grid. Replay each trace from reset, recompute the learned action scores from observations and verify candidate vectors. Require the original S-42 trajectories to match the published validation traces after excluding timing. Compare each model with passive operation, fixed ordering and its same-seed S model.

In the results, changed shortlist counts episodes where the set of shortlisted actions differs while both models share the same history. Changed command counts episodes with at least one different executed command. Comparisons stop at the first divergent command. Multiple seeds reuse the same operating conditions. Do not pool them as independent outage observations.

## Reproduction

Use the pinned Grid2Op environment and set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1. The final command checks the published archives using only the standard library.

```text
python -m scripts.grid2op_scale.ranker_data
python -m scripts.grid2op_scale.ranker_scaling fit
python -m scripts.grid2op_scale.ranker_scaling validate
python -m scripts.grid2op_scale.scaling_report --publish
python -m scripts.grid2op_scale.scaling_report
```

For fresh generation use a separate workspace with the original validation archives, an empty runs/grid2op/ranker-blocks cache and no ranker-scaling output directory. Generation resumes completed blocks in the local cache. The fit and report refuse to overwrite published files. Compare block hashes, fitted weights and case outcomes between runs. Wall times vary and therefore change the compressed trace hashes.
