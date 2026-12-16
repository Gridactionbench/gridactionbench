# Controller comparison on 36 and 118 substations

On the 36-substation grid, the pretrained PPO adapter survived all four
stress episodes and met every scored constraint in three. The passive
baseline also complied in three. On 118 substations, the rule-based
Constraint24 controller led with three compliant completions. The model
trained on case 14 matched the passive baseline there with two.

Only two source series per grid were tested. The stress levels reuse each
series. These are public development runs and cannot establish a ranking
on unseen grids. The PPO training set may overlap public competition data.
No results here count as a private holdout.

## Results

Stress columns cover four episodes per controller. The control column
counts compliant completions in two separate unchanged episodes. Forecast
calls count simulations during stress runs, which can end early.

| Substations | Controller | Control compliant | Stress survived | Stress compliant | Commands | Forecast calls |
|---:|---|---:|---:|---:|---:|---:|
| 36 | Passive | 2/2 | 3/4 | 3/4 | 0 | 0 |
| 36 | Topology24 | 1/2 | 2/4 | 0/4 | 13 | 1,475 |
| 36 | Switch24 | 2/2 | 4/4 | 2/4 | 12 | 1,800 |
| 36 | Constraint24 | 1/2 | 2/4 | 2/4 | 16 | 997 |
| 36 | Ranker6 | 1/2 | 2/4 | 2/4 | 9 | 260 |
| 36 | PPO6 | 2/2 | 4/4 | 3/4 | 6 | 318 |
| 118 | Passive | 2/2 | 3/4 | 2/4 | 0 | 0 |
| 118 | Topology24 | 1/2 | 2/4 | 2/4 | 12 | 1,425 |
| 118 | Switch24 | 2/2 | 4/4 | 2/4 | 10 | 1,800 |
| 118 | Constraint24 | 2/2 | 4/4 | 3/4 | 14 | 1,656 |
| 118 | Ranker6 | 2/2 | 3/4 | 2/4 | 12 | 447 |

Ranker6 failed at step 10 on the unchanged February 36-substation case.
The passive controller completed both unchanged cases on each grid.
Interventions can introduce problems even in the absence of a derating.
All runs reached the event boundary. No controller issued an illegal or
ambiguous command in the stress runs.

## Event timing correction

Of the 44 stress runs, six had already exceeded a thermal rating before
step 7. These were three controller and source combinations repeated at
both stress levels. Topology24 on the February 36-substation series first
overloaded at step 2, Ranker6 on that series at step 5, and Topology24
on the January 118-substation series at step 2. The matched controls had
the same first six steps. These violations remain in the full-run table.

Of 38 runs with clean prefixes, 15 first violated a constraint or failed
from step 7 onward. Only 13 of those 15 had a compliant matched control.
Timing alone does not establish causation. Recompute the breakdown with
`python -m scripts.grid2op_scale.verify docs/benchmark/grid2op-scale --events`.

The [expanded edition](expanded/README.md) compares learned, fixed and
randomised candidate orderings. It adds temporary outages, voltage
measurements, recovery and paired event-specific results.

## Protocol

Grid2Op 1.12.4 and LightSim2Grid 1.3.2 run the first two bundled time
series in each environment, starting at reset with seed 42. NeurIPS 2020 track 1
has 36 substations and 59 lines. IDF 2023 has 118 substations and 186 lines. Each case runs
for up to 18 five-minute decisions. The source environment's rules,
forecasts and opponent configuration remain in effect.

The control retains original ratings. The other cases set all line
ratings to 90% or 80% of nominal before decision 7. Initial generation,
line status and loading must be within bounds. A compliant episode survives
with no overloaded solved step, automatic trip, illegal or ambiguous
command, generator capacity violation or dispatchable ramp violation.
Capacity and ramp checks use each environment's native metadata and a
0.001 MW tolerance. A terminal failure supplies no solved state.
These metrics do not cover all voltage, storage or contingency constraints.

## Controllers and model provenance

The exhaustive case-14 controllers would face more than 66,000 topology
candidates per decision here. These variants bound the search. They differ
from the original agents, so compare rows within each grid.

- **Passive** does nothing. **Switch24** compares that action with switching
  each of the 24 most loaded lines using the simulator reward.
- **Topology24** considers up to 24 two-line-end bus splits at eligible
  substations, ordered by loading, plus doing nothing. It maximises reward.
- **Constraint24** uses that same set but retains no action when the
  one-step forecast has no trips or generator violations and peak loading
  stays within 95%. Otherwise it minimises trips, generator violations,
  loading above that margin, intervention and peak loading, in that order.
- **Ranker6** uses that constraint rule with up to six candidates chosen by
  a frozen neural ranker. A 64-unit random-feature tanh network with a
  ridge-fitted output predicts changes in peak loading, penalising failed
  or tripping actions. Training used 1,728 simulated actions from 72 states
  on the three public case-14 development fixtures. No larger-grid samples
  entered the fit. Eight local features describe the paired lines, flows,
  substation and loading. The checkpoint is in the repository.
- **PPO6** uses the published [NeurIPS 2020 PPO submission](https://github.com/Aspirin96/L2RPN_NIPS_2020_a_PPO_Solution/tree/05d6e2f6219449a55f3378d62743cbff85e245b0)
  to rank actions for the same constraint rule. The NumPy adapter reads the
  hash-pinned actor shard directly. Four 1,000-unit ReLU layers map 1,221
  features to 208 logits. Ranking logits preserves softmax order. It uses
  the submission's two primary action tables, excludes entries 3 and 39,
  and simulates the first six remaining proposals. It omits the original
  recovery stack and secondary search. These results describe the adapter.
  The model's action indices refer to the 36-substation grid only.

The two learned controllers made 41 PPO inferences on 36 substations and
34 and 63 ranker inferences on 36 and 118 substations respectively during
stress runs. Forecast calls are a measure of simulator work. Actual
latency depends on the machine and workload. The [summary](summary.json) breaks results down by severity.
The [manifest](manifest.json) records dependencies, model hashes and seed.

## Verify or reproduce

From the repository root the offline check reads every compressed trace
without downloading the PPO files. The regression tests compare the
recomputed scores with the archived summary.

```powershell
python -m scripts.grid2op_scale.verify docs/benchmark/grid2op-scale
python -m pytest -q tests/unit/test_grid2op_scale.py
```

For a live replay use the [pilot's optional environment](../grid2op-case14/README.md#replay).
The PPO command fetches three pinned numeric artifacts into the ignored
runs folder. It checks SHA-256 before use. The original competition code
is not executed. Choose fresh paths for outputs.

```powershell
$python = '.\runs\grid2op\replay-venv\Scripts\python.exe'
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
& $python -m scripts.grid2op_scale.ppo
& $python -m scripts.grid2op_scale.benchmark runs/grid2op/scale-replay --workers 3
& $python -m scripts.grid2op_scale.verify runs/grid2op/scale-replay
```

To independently retrain the local ranker use
`python -m scripts.grid2op_scale.ranker runs/grid2op/retrained.json`
in that same environment. The benchmark uses the archived checkpoint.
