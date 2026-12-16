# Expanded Grid2Op evaluation

**PPO6 completed 15 of 18 stress runs within the original constraints on
36 substations.** Its fixed ordering completed 12 within the constraints,
and the three random orderings completed 10, 13 and 13. On 118 substations
the case-14 ranker and its fixed ordering both complied in 8 of 18 runs.
Random orderings ranged from 6 to 11. These results do not establish that
learning improves performance across networks.

[All controller results and costs](RESULTS.md) · [Machine-readable scores and trace hashes](summary.json) · [Frozen run settings](manifest.json)

## What changed

The [original experiment](../README.md) is preserved. This edition uses
12 non-overlapping windows instead of four, with three stress cases and a
control in each. The 36-substation panel has 14 policies, including the
PPO variants. The 118-substation panel has nine. The 552 runs cover 9,556
simulator transitions. Of these runs, 138 are controls and 414 are stress
runs. These totals include repeated policies on shared inputs. Do not
interpret them as independent samples.

| Stress outcomes | 36 substations | 118 substations |
|---|---:|---:|
| Runs | 252 | 162 |
| Survived | 216 | 145 |
| Complied for the full run | 174 | 70 |
| Violated before the event | 30 | 30 |
| First violation from step 7 / clean prefixes | 48/222 | 62/132 |
| Violated while matched control complied | 34 | 12 |
| Complied including voltage screen | 154 | 70 |
| Recovered / violated during active event | 38/72 | 44/62 |
| Stayed clean from recovery through the end | 36 | 24 |

Every run reached step 7. Of 354 stress runs clean before that step, 110
had a later violation or failure. Only 46 of those had a compliant matched
control. A new violation does not by itself identify its cause.

The existing score covers survival, loading, trips, action legality,
generator output and dispatchable ramps. It remains directly visible.
Twenty stress runs that complied on these measures had a voltage excursion.
All 20 occurred on the smaller grid. None of the 138 outage runs ended
with line 0 back in service. A grid can resume compliant operation while
that line remains disconnected.

## Windows and interventions

Both grids retain the original two public series. For each series the
first three feasible starts on a 24-step sampling grid were used. The
runner requires connected lines and no initial overload or generator
capacity violation. Offsets count five-minute intervals from reset.

| Grid | Series | Start offsets |
|---|---|---|
| 36 | Scenario_august_dummy | 0, 24, 48 |
| 36 | Scenario_february_dummy | 0, 24, 48 |
| 118 | 2035-01-15_0 | 0, 24, 48 |
| 118 | 2035-08-20_0 | 0, 24, 216 |

Each controller starts from a copy of the same seeded state. The simulator's
random opponent is replaced with either no intervention or a scheduled
line disconnection. The control has unchanged ratings throughout. In the
two thermal conditions the runner reduces all ratings to 90% or 80% of
nominal on steps 7–12, restoring them before step 13. In the outage case
the simulator holds line 0 out of service on steps 7–9. The restriction
ends at step 10. Ending it does not reconnect the line. This is a single
contingency probe. It does not establish N−1 security. The original
experiment used persistent rating reductions and native opponents.
Scores across editions should not be treated as a before-and-after trend.

## Scoring and cost

- **Pre-event** records any original-score violation on steps 1–6.
  **New** requires a clean prefix and a violation or failure from step 7.
  **Stress-only** additionally requires that the same controller completed
  the corresponding control within all original constraints. Controls
  recur in three pairs. These are descriptive comparisons.
- **Voltage** uses the two ends of each connected line at solved steps.
  Divide measured kV by the corresponding backend nominal kV. Values
  outside 0.90–1.10 per unit trigger a separate screen. This deliberately
  broad research band is an assumption, not a grid-code compliance test.
  No voltage record is imputed for a failed transition.
- **Recovery** is measured among runs with an original-score violation
  or failure during the intervention. Confirmation requires two consecutive
  clean solved steps after release. The minimum delay is ten minutes.
  Terminal failure cannot recover. Mean delay includes confirmed cases
  only. A separate count requires the run to stay clean after confirmation.
  This measures operating conditions, independently of line reconnection.
- **Fixed and random baselines** retain the [original controller gate and
  candidate pools](../README.md#controllers-and-model-provenance). Fixed
  order follows loading for Ranker6 and table order for PPO6. The seeds
  11, 29 and 47 yield reproducible shortlists using the seed and decision
  index. The learned and alternative versions can evaluate up to six
  proposals in addition to the no-op. Actual search frequency, trajectory
  length and compute differ. PPO6 on 36 used 1,428 calls versus 1,403
  fixed. Ranker6 on 118 used 2,026 versus 2,058 fixed.
- **Wall and process CPU time** include selection, simulator lookahead
  and decision logging. They exclude setup and the subsequent live step.
  The archive was produced with three parallel workers. CPU timing is
  coarse and wall time depends on contention. Totals are sums of decision
  intervals, not elapsed time for the whole experiment.

The source series are public and correlated within each grid. Distinct
windows increase operating coverage but do not provide additional source
series or an independent training exclusion guarantee. PPO6 is a NumPy
adapter with a simulator gate. Training overlap remains unknown.

## Native PPO check

Across the 24 PPO6-learned runs, the published TensorFlow SavedModel
returned the same ordered six candidates as the archive on **242 of 242**
actor calls (162 distinct input vectors). These are repeated decisions
within six windows. This verifies the shortlist before legality checks
on these inputs only. The benchmark supplies its own simulator gate and
does not reproduce the full competition controller.

Replay reconstructed each input from the observation vector using the
upstream indices and checked the NumPy scores against the archive.
Across 50,336 scores the maximum absolute difference between native and
archived logits was 0.000335694 (rounded up). The maximum absolute
difference between native probabilities and softmax of archived logits
was 0.000002027 (rounded up). The regression tolerances of 0.0005 and
0.000005 were chosen after measuring these differences. Candidate IDs
and order must match exactly.

To reproduce this optional check, first follow the environment setup
below and fetch the PPO artifacts. Use a separate Python 3.13.5 environment
for TensorFlow. The check downloads three additional hash-pinned model
files into the ignored runs directory and loads the upstream graph.

```powershell
& $python -m scripts.grid2op_scale.parity collect
& $python -m venv runs/grid2op/tf
$tf = '.\runs\grid2op\tf\Scripts\python.exe'
& $tf -m pip install tensorflow==2.20.0 numpy==2.5.5
$env:TF_ENABLE_ONEDNN_OPTS='0'
& $tf -m scripts.grid2op_scale.parity check
```

## Evidence and replay

Every compressed JSON record includes the issued action as sparse changes
from the native no-op vector, each simulated candidate and its forecast
outcome, ranking scores where used, timing, generator outputs, topology,
currents, endpoint voltages, status, trips and simulator exception types.
The verifier checks the chosen action against the recorded forecasts,
compares prefixes to matched controls, recomputes physical outcomes and
compares trace hashes and scores to the stored summary. These checks
establish consistency. They cannot authenticate a rewritten archive and
rewritten hashes without a trusted copy.

From the repository root, the standard-library verifier requires neither
Grid2Op nor downloaded weights.

```powershell
python -m scripts.grid2op_scale.audit docs/benchmark/grid2op-scale/expanded
python -m scripts.grid2op_scale.verify docs/benchmark/grid2op-scale --events
```

Use the [pinned simulator environment](../../grid2op-case14/README.md#replay)
for action replay. It reconstructs each command and checks states, trips,
intervention duration and termination without invoking the models. Omit
`--all` to run a six-trace sample. The full benchmark additionally needs
the original PPO artifacts. Use an unused output directory for a new run.

```powershell
$python = '.\runs\grid2op\replay-venv\Scripts\python.exe'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
& $python -m scripts.grid2op_scale.replay docs/benchmark/grid2op-scale/expanded --all
& $python -m scripts.grid2op_scale.ppo
& $python -m scripts.grid2op_scale.expanded runs/grid2op/new-edition --workers 3
& $python -m scripts.grid2op_scale.audit runs/grid2op/new-edition
```

Use `--resume` only for an interrupted run with matching code and settings.
The runner refuses to overwrite an existing summary.
