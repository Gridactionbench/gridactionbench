# Case-14 transfer to unseen demand profiles

ConstraintGreedy met every scored constraint in **10 of 14 stress cases**,
compared with **8 of 14** for TopologyGreedy. Both survived 12. The two
extra compliant completions came from different days. The paired 95%
bootstrap interval for the difference spans 0 to 28.57 percentage points,
so this small sample does not establish a general advantage.

| Controller | Compliant under reduced ratings | Compliant during maintenance | Stress survival | Stress compliance | Commands | Forecast calls |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DoNothingAgent | 1/7 | 5/7 | 7/14 | 6/14 | 0 | 0 |
| TopologyGreedy | 4/7 | 4/7 | 12/14 | 8/14 | 105 | 85,204 |
| PowerLineSwitch | 2/7 | 5/7 | 11/14 | 7/14 | 84 | 9,261 |
| ConstraintGreedy | 5/7 | 5/7 | 12/14 | 10/14 | 20 | 4,006 |

All controllers passed all seven unstressed controls. Command and forecast
counts cover stress cases only. Runs can end early. ConstraintGreedy
averaged 9.0 forecast calls per executed step compared with 179 for
TopologyGreedy. Its main weakness was maintenance survival. It completed
five maintenance runs while each other controller completed six.

| ConstraintGreedy compared with | Wins | Ties | Losses | Compliance difference in percentage points | Day bootstrap 95% interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| DoNothingAgent | 4 | 10 | 0 | +28.57 | 7.14 to 42.86 |
| TopologyGreedy | 2 | 12 | 0 | +14.29 | 0 to 28.57 |
| PowerLineSwitch | 3 | 11 | 0 | +21.43 | 7.14 to 42.86 |

The seven dates are consecutive. Their independence is unproven. Against
TopologyGreedy, five days tied and two favoured ConstraintGreedy. Under
the assumption of independent, equally likely signs on discordant days,
the two-sided exact sign test gives 0.50. Treat the bootstrap intervals
as descriptive. The private draw uses public data and cannot establish
independent collection or exclusion from another model's training set.

## Run history

A failed candidate forecast left Grid2Op's forecast copy unable to accept
new thermal ratings. The first attempt completed 82 runs. After fixing the
runner to reset only that forecast copy, we replayed all 84 runs using the
same input hashes, private assignments, and controller code. All 82
overlapping traces and summaries matched apart from timing. The report
uses only the complete replay. Both selection hashes are recorded.

## Design

This test uses seven additional days from Grid2Op 1.12.4's education
redispatch dataset with the [pilot grid and scoring rules](README.md).
The time series are public. A private draw selects one window per day
starting within the first 48 five-minute intervals and assigns seven
distinct outage lines without replacement. No selected active-load vector
duplicates a development row or a row from another selected day after
alignment by load name.

Each day supplies three matched 36-step runs per controller. The control
keeps the original inputs. The thermal case reduces every current rating
by 25% before decision 7. The maintenance case takes the assigned line out
of service from step 7 onward. Only the latter two count toward the stress
total. The original pilot had different cases, so compare controllers
within this experiment.

## Controllers

- **DoNothingAgent** issues no commands and uses no simulation calls.
- **TopologyGreedy** compares 179 topology candidates using RedispReward.
- **PowerLineSwitch** compares doing nothing with switching each of 20
  lines using the same reward. Its action space differs from the others.
- **ConstraintGreedy** uses the same candidates as TopologyGreedy. It
  simulates doing nothing first. If that forecast is legal and solved,
  with no automatic trips or generator violations and peak loading at or
  below 95%, it stops. Otherwise it rejects illegal, ambiguous and failed
  forecasts, then minimises trips, generator violations and peak loading
  above 95%, in order. Ties favour doing nothing, then lower peak loading.
  If no candidate qualifies it does nothing. Compliance uses 100% of
  rating. The 95% margin affects decisions only.

All controllers receive Grid2Op's normal observations and forecasts. The
runner keeps the private draw separate from controller inputs.

## Uncertainty and scope

A paired win means only ConstraintGreedy complied. A loss means only its
comparator complied. Both successes and both failures count as ties. The
95% percentile interval uses the exact distribution of resampling seven
days with replacement, keeping both stresses and all controllers together.
Seven days on one simulated network provide descriptive evidence only.
The source data is public and could have been seen by other agents.

## Replay

Use the [pilot environment](README.md#replay) from the repository root.
These commands create a fresh selection. Save the printed SHA-256 value
before starting the controllers.

```powershell
$python = '.\runs\grid2op\replay-venv\Scripts\python.exe'
& $python -m scripts.grid2op_case14.transfer new01 --prepare-only
$commitment = Read-Host 'Selection SHA-256'
& $python -m scripts.grid2op_case14.transfer new01 --resume --workers 3
& $python -m scripts.grid2op_case14.transfer_report new01 $commitment
```

The commitment covers the seed, assignments, simulator inputs, package
versions and controller and runner code hashes. The report verifies source
and forecast rows, paired resets, observed demand, outage schedules and
trace scores. Only the [aggregate report](transfer.json) is public.
Selections and individual traces stay in the ignored
`holdouts_private/grid2op_case14` directory.

To replay the same selection, use a new edition name with
`--replay new01 --commitment $commitment`. Exact replication requires the
original private selection. A new draw reuses the same days and cannot
serve as another independent sample.
