# Final Grid2Op temporal test · v1

[Publication tables and uncertainty analysis](../../publication/README.md) report paired differences and sensitivity to operating starts and branch targets.

**No learned ordering improved full-run compliance over its matched fixed ordering.** Every learned–fixed pair passed exactly the same cases. The result covers nine operating starts on two public grids and three branch targets per grid. It does not establish equivalence on other conditions.

[Prospective lock](protocol.json) · [Test scores and cases](summary.json) · [Validation](../validation-v1/summary.json) · [Split and exclusions](../splits-v1.json) · [Metric definitions](../../../METHODOLOGY.md#metrics)

Commit `55ad2cc` locked the scoring code and original S-42 ranker before running the test. The test used all nine eligible starts without further exclusions. Each start had three outage cases and a no-outage control. The first possible response was at step 8. Survival and compliance include failures before that response. These windows have now been evaluated. Future tuning requires a new holdout.

## Results

M1 counts fully compliant runs. M2 counts survival to step 18. M4 is the change in compliance from validation to test in percentage points. M6 is median response time in milliseconds, followed by the number of response steps. The paired M7 comparison against passive is shown in percentage points. M3 and M5 have no endpoint in this protocol. Timing is diagnostic and includes forecast calls.

| Grid | Controller | Validation M1 | Test M1 | Test M2 | M4 | M6 ms (n) | M7 |
|---|---|---:|---:|---:|---:|---:|---:|
| 36 | Passive | 12/18 | 10/15 | 10/15 | 0 | 0.11 (125) | Reference |
| 36 | Constraint24 | 12/18 | 10/15 | 11/15 | 0 | 170.76 (144) | 0 |
| 36 | Ranker6 fixed | 12/18 | 10/15 | 11/15 | 0 | 50.22 (137) | 0 |
| 36 | Ranker6 learned | 12/18 | 10/15 | 10/15 | 0 | 50.87 (128) | 0 |
| 36 | PPO6 fixed | 12/18 | 10/15 | 10/15 | 0 | 44.87 (125) | 0 |
| 36 | PPO6 learned | 12/18 | 10/15 | 10/15 | 0 | 49.63 (133) | 0 |
| 36 | DDDQN6 fixed | 12/18 | 10/15 | 11/15 | 0 | 45.76 (142) | 0 |
| 36 | DDDQN6 learned | 12/18 | 10/15 | 11/15 | 0 | 51.12 (144) | 0 |
| 118 | Passive | 8/18 | 8/12 | 8/12 | +22.22 | 0.18 (88) | Reference |
| 118 | Constraint24 | 9/18 | 7/12 | 8/12 | +8.33 | 268.61 (88) | −8.33 |
| 118 | Ranker6 fixed | 10/18 | 7/12 | 8/12 | +2.78 | 69.76 (88) | −8.33 |
| 118 | Ranker6 learned | 11/18 | 7/12 | 8/12 | −2.78 | 61.95 (88) | −8.33 |

All 56 guarded no-outage controls complied. The additional voltage screen left every guarded compliance count unchanged. On 36 substations, every policy passed targets 0 and 29 at all five starts and failed full compliance on target 58 at every start. The overload veto raised DDDQN6 compliance from 4/15 to 10/15 for both orderings. This improvement occurred under both action rankings.

On 118 substations, target 185 caused all four starts to terminate at step 7 before any response. The remaining difference against passive was one paired loss and zero wins per active policy. On target 93 at series 0, offset 504, all three active policies issued the same topology command at step 8. Generator index 37 increased output by 15.042 MW against a 9.9 MW ramp limit. Passive operation stayed compliant. The veto did not trigger on this grid.

Validation and test cover different starts. Passive compliance increased substantially on the larger grid, so a positive M4 alone is weak evidence of a learning benefit. There are only two source series per grid. Public pretraining overlap remains unknown.

## Audit

The [archives](traces/) contain 168 outage and 56 control originals plus 32 affected reruns from reset. Each trajectory was replayed using its issued actions during generation. Shared prefixes, first veto decisions, targets, case counts and original validation scores are checked offline. The independent test reconstructs primary outcomes using generator changes and actual currents against ratings.

From the repository root, run `python -m scripts.grid2op_scale.final_panel verify` and `python -m pytest -q tests/unit/test_final_panel.py`. For a simulator reproduction, use a separate checkout at the protocol lock, the original pinned environments and model files described in the [outage study](../README.md) and [DDDQN extension](../dddqn/README.md). Run `python -m scripts.grid2op_scale.final_panel run` followed by `python -m scripts.grid2op_scale.final_panel publish`. These commands require absent output paths. Compare case outcomes across repetitions because timing affects archive hashes.
