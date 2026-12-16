# Transfer to two additional public demand days

**The PPO ordering advantage reversed on these days.** On the same
36-substation network, learned PPO6 complied in 13 of 18 stress runs,
compared with 15 for fixed ordering. On the [earlier days](../grid2op-scale/expanded/README.md)
the counts were 15 and 12. Of the 18 new pairs, learned ordering alone
complied once and fixed alone complied three times. Passive and Switch24
also complied in 15 runs each. Learned Ranker6 complied in 13 runs versus
six for its fixed ordering, with ten learned-only and three fixed-only passes.

These are descriptive comparisons across six windows on just two days.
No controller demonstrated a general advantage over passive operation.
The 18 stress cases share inputs and the policies share many trajectories.

## What changed

We supplied the public Grid2Op 1.12.4 ICAPS 2021 time series to the
original NeurIPS 2020 track 1 environment. We retained its grid, ratings,
rules, frozen controllers, seed 42 and [event and scoring protocol](../grid2op-scale/expanded/README.md).
The experiment uses April 8 and August 12, 2012, with starts at midnight,
02:00 and 04:00 on each day. We checked reset feasibility before scoring.
Each run covers up to 18 five-minute steps. At step seven the intervention
is a 10% or 20% rating reduction for six steps, or a three-step outage
of line 0. Each policy also has an unchanged control for every window.

The [input manifest](../../../scripts/grid2op_scale/icaps.json) pins the
two sources and protocol. Across the full files, neither new day's actual
or forecast active demand vectors matched any actual or forecast vector
in the original two series or the other new day. The check compares all
37 named loads at float32 precision across 576 new and 1,730 original
time points, each with a forecast. This rules out exact demand duplicates.
It cannot establish statistical independence or exclude PPO training overlap.
The grid is shared, the dates are public and this is a transfer test only.

## Results

All 336 runs contain 5,550 transitions in total. Of 84 controls, 71
survived and 51 complied. Of 252 stress runs, 200 survived, 131 complied
and 98 also met the 0.90-1.10 per-unit voltage screen. Six ended before
the event. Of the 204 stress runs with clean prefixes that reached step
seven, 73 subsequently violated a constraint or failed. In 27 pairs only
the stressed run violated, and in five only the control violated. The
remaining 48 stress runs already had a violation before step seven,
including the six early terminations.

Controls show compliant runs out of six. Survival, compliance and voltage
counts refer to 18 stress runs each. The voltage column requires compliance
as well. Stress-only counts violations paired with a compliant control.
Calls count forecast simulations. The final column gives learned-only /
row-only passes against the learned policy in that family.

| Policy | Controls | Survived | Complied | With voltage | Stress-only | Calls | Paired passes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Passive | 6 | 17 | 15 | 15 | 3 | 0 | - |
| Topology24 | 2 | 14 | 5 | 5 | 1 | 7150 | - |
| Switch24 | 6 | 18 | 15 | 15 | 3 | 8100 | - |
| Constraint24 | 4 | 11 | 7 | 0 | 5 | 4745 | - |
| Ranker6-learned | 5 | 17 | 13 | 10 | 2 | 1559 | 0 / 0 |
| Ranker6-fixed | 2 | 14 | 6 | 3 | 0 | 1530 | 10 / 3 |
| Ranker6-random11 | 3 | 11 | 8 | 3 | 2 | 1477 | 8 / 3 |
| Ranker6-random29 | 3 | 15 | 7 | 3 | 2 | 1572 | 6 / 0 |
| Ranker6-random47 | 1 | 9 | 4 | 0 | 1 | 1446 | 9 / 0 |
| PPO6-learned | 4 | 15 | 13 | 13 | 0 | 1422 | 0 / 0 |
| PPO6-fixed | 6 | 17 | 15 | 15 | 3 | 1528 | 1 / 3 |
| PPO6-random11 | 3 | 15 | 9 | 3 | 0 | 1479 | 7 / 3 |
| PPO6-random29 | 3 | 18 | 10 | 10 | 0 | 1602 | 3 / 0 |
| PPO6-random47 | 3 | 9 | 4 | 3 | 5 | 1332 | 10 / 1 |

## Verification

All 336 archived action sequences replayed successfully. The native
TensorFlow 2.20.0 SavedModel matched all 249 ordered PPO shortlists on
137 distinct inputs. Maximum absolute errors were below 0.000275 for
logits and 0.00000436 for probabilities, within the earlier tolerances.
This checks candidate ordering before legality filtering. The simulator
gate remains specific to this benchmark.

The [summary](summary.json) includes trace hashes and per-condition scores.
The offline checks use the Python standard library. Run from the repository root.

```powershell
python -m scripts.grid2op_scale.icaps verify docs/benchmark/grid2op-icaps
python -m scripts.grid2op_scale.icaps_report
```

For simulator replay and optional regeneration, use the [pinned simulator
and separate TensorFlow environments](../grid2op-scale/expanded/README.md#native-ppo-check).
Replay needs no model weights. Regeneration needs a fresh output folder.

```powershell
& $python -m scripts.grid2op_scale.icaps replay docs/benchmark/grid2op-icaps
& $python -m scripts.grid2op_scale.ppo
& $python -m scripts.grid2op_scale.parity collect --icaps
$env:TF_ENABLE_ONEDNN_OPTS='0'
& $tf -m scripts.grid2op_scale.parity check --icaps
& $python -m scripts.grid2op_scale.icaps run runs/grid2op/icaps-new
```
