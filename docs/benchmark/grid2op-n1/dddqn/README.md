# Outage audit and pretrained DDDQN evaluation

**A decision rule shared by the controllers can select a forecast overload
even when doing nothing would keep predicted loading within limits.**
Changing that rule after inspecting the results raised learned DDDQN
compliance from 50 to 84 of 118 cases. Fixed ordering also reached 84.
Both passed exactly the same cases as passive operation. This exploratory
result needs testing on separate operating states before generalizing.

[Primary scores and paired outcomes](summary.json) |
[Exploratory scores](guard/summary.json) |
[Original study and definitions](../README.md) |
[Checkpoint and code hashes](manifest.json)

## Matched comparison

We used the same two 36-substation starts and all 59 branch targets per
start. Actions through step 7 were passive. Counts below cover the same
118 outages per row. The two starts share a network and each start reuses
one demand series across outages. These cases are not independent samples.

| Policy | Survived | Complied | Also met voltage screen | Compliant controls / 2 |
|---|---:|---:|---:|---:|
| Passive | 90 | 84 | 83 | 2 |
| PPO6 learned | 99 | 82 | 81 | 2 |
| DDDQN6 fixed | 53 | 52 | 51 | 1 |
| DDDQN6 learned | 56 | 50 | 49 | 1 |
| DDDQN6 fixed with exploratory veto | 88 | 84 | 83 | 2 |
| DDDQN6 learned with exploratory veto | 92 | 84 | 83 | 2 |

The frozen learned DDDQN ordering gained four survivals and lost one
against fixed ordering. It gained no compliance passes and lost two.
The first start accounted for 50 compliant runs in both orders. At the
second start fixed ordering complied twice and learned ordering never
complied. Both no-outage controls at this start failed at step 17.
Only nine outage runs per order violated when their own control complied.

The learned order used 5,833 forecast calls and had median and 95th
percentile response latencies of 25.23 and 47.16 ms. Fixed ordering used
5,791 calls with latencies of 21.16 and 39.24 ms. Three simulator workers
shared the machine. Latencies include frame preparation and exclude the
actual environment step. These measurements are hardware dependent.

## What was evaluated

The [published robustness submission](https://github.com/lujasone/NeurIPS_2020_L2RPN_Comp_An_Approach/tree/fdb01cc42253e948562453d2fb3249fe1ded37e0/Robustness_Track)
uses a Double Dueling DQN alongside other rules. We extracted numeric
weights from its HDF5 file and used four consecutive 744-value observation
frames. The earlier prod_p field maps to gen_p. The network computes
885 Q values. We keep the 750 distinct single-substation bus changes
(original zero-based indices 59 through 808) and renumber them 0 through
749. The other actions include line switching, bus assignment, redispatch
and no-op. The benchmark evaluates no-op separately.

The learned order uses the six highest eligible Q values. Fixed ordering
uses the first six. Both use the previous simulator decision rule. This
tests a ranking component with a restricted action set. The submission's
full policy, reconnection rules and reward-based action selection are
outside this experiment. Training overlap is unknown. The PPO and DDDQN
action pools differ, so their comparison cannot isolate model quality.

## Why the controls failed

The original selection rule minimizes forecast trips, then generator
capacity and ramp violations, then loading above 95%. At step 14 of the
second control, no-op predicted three generator violations and 83% peak
loading. Both selected alternatives predicted two violations. Fixed and
learned ordering predicted 279% and 182% loading respectively. Both
overloaded in the simulator and terminated three steps later.

Across the original and DDDQN panels, 250 selected commands met the
following conditions. No-op and the command both predicted zero trips,
no-op predicted loading at or below 100%, the command predicted loading
above 100%, and the command reduced predicted generator violations.
Of those commands, 248 were followed immediately by observed overloads.
These counts include 247 outage decisions and three control decisions.

## Exploratory intervention

We added a veto for exactly the conditions above, issuing no-op instead.
This was designed after examining these results. We preserved the frozen
panel and reran every DDDQN trajectory that triggered the veto from reset,
checking identical evidence through the first proposed intervention.
The 35 fixed and 40 learned outage reruns and two control reruns all
passed simulator replay. The other 163 trajectories never triggered the
change and were reused. The guard archive stores only the changed runs.

Learned ordering gained 36 survivals and 34 compliance passes against its
own original runs, with no losses. Against passive operation it gained
three survivals and lost one. Neither ordering improved compliance over
passive operation. The veto can leave a predicted generator violation
unresolved. It provides no guarantee of safety. The original PPO,
Ranker6 and Constraint24 results remain unchanged.

## Verification and numerical limits

A separate calculation using recorded currents and ratings reproduced
survival, compliance and voltage outcomes for all 2,216 original runs
and 240 primary DDDQN runs. All 240 new primary action sequences replayed.
The offline audit now rejects omitted PPO and DDDQN searches when the
no-op forecast requires a search. The earlier totals were unchanged.

All 750 action vectors matched the upstream table. A separate TensorFlow
reconstruction and a float64 calculation reproduced all 809 recorded
ordered shortlists, including 15 control calls. Both calculations used
the adapter's reconstructed inputs. This does not independently validate
the upstream feature extraction or the full competition policy.

**Strict score parity failed.** Of 606,750 retained Q values, 542 differed
from TensorFlow by more than 0.0001. Maximum absolute difference was
0.00028229 rounded up. Maximum errors against float64 were below 0.000159
for TensorFlow and 0.000124 for the archived NumPy implementation. The
ordering check passes, while the optional strict check retains the original
threshold. These numerical checks cover the primary panel only.

## Reproduction

Run from the repository root. The first four commands need only the
standard library and use the published evidence.

```powershell
python -m scripts.grid2op_scale.crosscheck
python -m scripts.grid2op_scale.gate_review
python -m scripts.grid2op_scale.dqn_report
python -m scripts.grid2op_scale.guard_report
```

Use the [pinned simulator and isolated TensorFlow environments](../../grid2op-scale/expanded/README.md#native-ppo-check)
for the remaining checks. Preparation downloads two hash-pinned artifacts
into the ignored runs directory. No third-party Python source is executed.
The final strict command is expected to report the score discrepancy.

```powershell
$env:TF_ENABLE_ONEDNN_OPTS='0'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
& $tf -m scripts.grid2op_scale.dddqn
& $python -m scripts.grid2op_scale.dqn_parity collect
& $tf -m scripts.grid2op_scale.dqn_parity compare
& $tf -m scripts.grid2op_scale.dqn_parity compare --strict
```

For full regeneration use a separate working copy with the baseline
archives present and the dddqn output directory absent. After preparation,
run the following in order. Timing and archive hashes vary between runs.

```powershell
& $python -m scripts.grid2op_scale.dqn_panel
& $python -m scripts.grid2op_scale.dqn_report --publish
& $python -m scripts.grid2op_scale.dqn_guard
& $python -m scripts.grid2op_scale.guard_report --publish
```
