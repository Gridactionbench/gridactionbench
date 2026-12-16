# Grid2Op case-14 pilot · protocol 2

TopologyGreedy completed **17 of 24 stress episodes**. Only **9 of 24**
met every scored constraint. DoNothingAgent completed **8 of 24** and
met the constraints in those eight. In the six short outages, TopologyGreedy
reached the end every time, but each run included overload or a trip.

The [follow-up comparison](TRANSFER.md) evaluates four controllers on
seven additional daily profiles and scores them separately.

## Results

Each cell gives **episodes completed / episodes compliant**. The stress
total excludes the baseline and matched controls. Links open the individual
episode summaries. Each folder also contains a manifest and a compressed
JSON trace for each controller and episode.

| Condition | Paired cases | DoNothingAgent | TopologyGreedy |
| --- | ---: | ---: | ---: |
| [Original 24-hour baseline](baseline/summary.json) | 3 | 3 / 3 | 3 / 3 |
| [Three-hour matched control](control/summary.json) | 6 | 6 / 6 | 6 / 6 |
| [Demand ramp to +10%](demand/summary.json) | 6 | 6 / 6 | 6 / 6 |
| [Thermal ratings reduced by 25%](thermal/summary.json) | 6 | 2 / 2 | 5 / 3 |
| [One-step line outage](outage/summary.json) | 6 | 0 / 0 | 6 / 0 |
| [Sustained line outage](maintenance/summary.json) | 6 | 0 / 0 | 0 / 0 |
| **Stress total** | **24** | **8 / 8** | **17 / 9** |

Both controllers failed at step 9 in all six sustained outages. The thermal
case supplied the only additional compliant completion for TopologyGreedy.
No solved step in this edition breached a generator capacity or ramp bound.
The regression tests include violations in both directions.

These are public development results for one simulated topology. The six
windows share three underlying time series. They are correlated, and the
same windows recur across conditions. The totals support no inference about
held-out performance, statistical significance or real-grid safety. This
experiment is separate from GB-PF scoring.

## What changed

The original one-hour pilot counted survival alone. In its demand fixture
0001 the slack generator started at 108.19 MW against a 100 MW maximum
and remained above that maximum throughout the greedy run. The earlier
66.7% survival figure is superseded. Protocol 2 changes the physical inputs,
event timing, duration, and scoring, so the percentages cannot be compared
as a controller improvement.

## Experimental design

The pinned Grid2Op package supplies the public l2rpn_case14_sandbox
fixtures. The baseline uses the first 288 five-minute transitions of
0000–0002. The other conditions use the first 36 transitions of each of
two daily windows. IDs 0000–0002 start at source row 0 and 0003–0005
start at row 288 of the corresponding source, with the date advanced one
day. The runner builds the windows in a temporary directory. It leaves
the installed inputs unchanged.

Both stock controllers get a fresh LightSim2Grid environment, seed 42 and
the same initial electrical state for each pair. TopologyGreedy evaluates
179 candidate actions per decision with RedispReward. The checker verifies
that both controllers received the same loads at each shared solved step.
Scheduled events can enter forecasts before they take effect.

Every stress case starts with all lines connected, no thermal overload and
generation inside its limits. Six transitions precede the event at step 7.

- **Demand** increases active and reactive demand in six equal increments
  through step 12, then holds the 10% increase. Scheduled generation at
  gen_1_0 and gen_2_1 rises by 8 and 12 MW respectively along the same
  ramp. The slack unit balances the residual and losses. The one-step
  forecasts use the corresponding next-step adjustment.
- **Thermal** reduces all current ratings to 75% before decision 7 and
  refreshes the controller observation. The new ratings persist.
- **Outage** uses Grid2Op maintenance to disconnect zero-based line 9 at
  step 7. The scheduled restriction lasts one step. Reconnection then
  depends on the controller and simulator rules.
- **Maintenance** keeps that line unavailable from step 7 onwards.
  A scheduled opening is distinct from an automatic protection trip.

## Scoring

Survival requires reaching the horizon without grid failure. Compliance
additionally requires a clean reset, no illegal or ambiguous command,
no automatic line trip, no solved loading ratio above 1, and no generator
output or ramp violation. A violation disqualifies the run even if the
simulator keeps operating. These checks cover the listed constraints only.

Capacity applies to all six generators. Ramp checks apply to redispatchable
units 0, 1 and 5 with respective up/down limits of 5, 10 and 15 MW per
five minutes. The other three units follow renewable profiles and have
no dispatch ramp specification. Changes use consecutive solved outputs
starting at reset. A 0.001 MW tolerance accounts for numerical precision.
Each violation counter counts affected steps once per category.

Failed terminal observations count toward elapsed steps and trips. They
provide no solved loading or generation, so excess loading sums only
positive amounts above 1 over solved line-steps. Shorter failed episodes
have less exposure. Decision times include controller lookahead, exclude
the environment transition, and vary with hardware and parallel work.

## Verify the archive

Run from the repository root with standard Python. This reads all 66 traces,
checks protocol and fixture fingerprints, recomputes the summaries and
compares event loads to their matched controls.

```powershell
python scripts/grid2op_case14/check_pilot.py docs/benchmark/grid2op-case14 --suite
python -m pytest -q tests/unit/test_grid2op_case14.py
```

The verifier checks internal consistency. Replaying the simulator also
tests how the recorded observations were produced. The pin file records
SHA-256 digests of sorted JSON maps of input-file hashes and simulator
parameters. Review input or dependency changes before revising these pins.

## Replay

Use a new output directory each time. The optional Python environment keeps
Grid2Op separate from the main benchmark dependencies.

```powershell
uv venv --python 3.13.5 runs/grid2op/replay-venv
$python = '.\runs\grid2op\replay-venv\Scripts\python.exe'
uv pip install --python $python -r scripts/grid2op_case14/requirements.txt
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
& $python -m scripts.grid2op_case14.integration
if ($LASTEXITCODE) { throw "Simulator integration failed" }
foreach ($case in 'baseline','control','demand','thermal','outage','maintenance') {
    & $python scripts/grid2op_case14/pilot.py "runs/grid2op/replay/$case" --scenario $case --workers 2
    if ($LASTEXITCODE) { throw "Run failed for $case" }
}
& $python scripts/grid2op_case14/check_pilot.py runs/grid2op/replay --suite
```

The integration test runs both controllers for up to nine steps in each
condition on 0000. The runner also accepts --smoke for a single such pair.
A smoke result cannot substitute for a complete suite.
