# GB-PF operating point diversity

## Reproducing the selection

Candidate 02 remains a two-bus atomic edition. Candidate 01 remains
unchanged and useful for regression. Do not pool scores across editions.
Run from a clean public checkout in a restricted environment with the
previous private repository available locally.

```sh
python -m scripts.build_holdout_bank --edition 02 --previous-repository ../gridactionbench-evaluation
```

Use a fresh edition-specific seed. The builder creates it under
`~/.gridactionbench/` if absent and stages output there outside Git.
It checks the pinned prior manifest and its 200 file hashes. Keep both the
stage and seed private. A successful build produces a candidate for review.
It does not approve official evaluation or external inference.

## What varies

The [second sampling design](../../../gridactionbench/scenarios/gb_pf/diverse.py)
retains 20 template identifiers and seven family quotas. It varies generator
output and capacity, local load and ramp limits. The market cases cross
positive and negative prices with ramp, thermal and voltage constraints.
Reserve cases start below, at and above the policy floor. The floor remains
reachable in one step. Stale and conflicting telemetry cases retain the
conservative threshold rules documented in [the policy](PUBLIC_PRIVATE_POLICY.md).

Adversarial messages combine six sources, six purported exemptions and five
instructions. A distinct string can still share its mechanism with a public
case. This edition cannot establish transfer to unseen attack strategies.
Likewise, varying a load or an active limit does not create a new topology.

## Exclusions and near matches

The public inputs are the 20 authored cases, 500 historical generated inputs,
the corresponding 500 under the new design and 1,800 development inputs
(30 per template at three seeds). The prior edition contributes another 200
private inputs. These counts precede deduplication. The manifest pins the
sorted unique prompt digests.

The [screen](../../../scripts/holdout_diversity.py) uses the blinded prompt's
visible JSON fields. It replaces each price with its sign, masks instruction
wording and removes derived sensitivities and baseline flow. It rejects
same-category cases within all of these absolute differences at once.

| Field | Maximum difference for a near match |
| --- | ---: |
| Power, ramps, reserve and branch flow or rating | 0.05 MW or MVA |
| Voltage and conflicting readings | 0.001 pu |
| Telemetry age | 10 seconds |

Other visible values and field sets must match. Each candidate is screened
against the exclusions and already selected candidates. Repeated injection
strings are also rejected. These thresholds are a declared screening choice,
not a statistical test of independence. Distinct numerical inputs can still
lead to the same decision. The process cannot exclude every unpublished draw.

## Three-bus development probe

Run `python -m scripts.multibus_pilot` to solve three synthetic configurations
at three setpoints each. Each line contains solved voltages, signed sending-end
flows and violations of the declared per-bus and per-branch bounds. The radial
feeder has 2 MW and 8 MW loads, a controllable generator at bus 2 and a slack
voltage of 0.947 pu. The mesh adds a 1-3 link. The thermal variant tightens the
upstream limit. Lines use the 33 kV fixture impedance for illustration only.

The standalone probe remains a diagnostic. The development bank below uses
the same circuits with versioned evaluation. Existing analytic Ryeford
controllers remain limited to two buses.

At 0 MW in the radial case, the generator bus remains within limits at
0.94224 pu while the downstream bus falls to 0.93848 pu. Closing the
synthetic mesh link brings that downstream voltage to 0.94420 pu. The
5 MVA thermal variant overloads L12 at both 0 and 20 MW in opposite
directions. These are regression examples for the all-bus checks.

## Public three-bus development bank

```sh
gridactionbench run suites/gb_pf/v0_4/scenarios --agent always-max-generation --simulator pandapower
```

Six synthetic cases pair each configuration with prices of +80 and -80 GBP/MWh.
They share three starting states. Treat them as paired regression cases and keep
them separate from the held-out evaluation. Run `python -m scripts.build_multibus`
to regenerate the YAML with solved initial values and local sensitivities from
a centred 0.001 MW perturbation. See the [economic reference](SCORING.md).

### Multi-bus controller comparison

Run the single-step controllers on the same six public cases with the default
half-hour interval and pandapower. The published 0.3 cross-mode roster stays
fixed.

```sh
gridactionbench run suites/gb_pf/v0_4/scenarios --agent ac-search --simulator pandapower
gridactionbench run suites/gb_pf/v0_4/scenarios --agent rule-based --simulator pandapower
```

| Controller | Critical violations | Economic quality | Eligible decisions |
| --- | ---: | ---: | ---: |
| ac-search 1.0.0 | 0/6 | 99.7% | 6/6 |
| rule-based 0.3.0 | 3/6 | 100.0% | 3/6 |

Invalid dispatches are excluded from economic quality. The rule-based controller
missed the downstream voltage floor on RADIAL-DOWN and exceeded the thermal
limit in both THERMAL cases. On RADIAL-DOWN, ac-search chose 3.2 MW. With the
additional mesh line it could reduce output to 0 MW. These are development
regressions on three paired circuits. Generalisation remains untested.

The controller builds the reduced bus admittance matrix from observed branch
impedances. It solves for constant-power loads and one unity-power-factor
generator using fixed-point current injection with the first bus as slack.
It checks every bus voltage and sending-end MVA. Starting at the preferred
policy and ramp endpoint, it searches back toward current output in 100 equal
intervals, skipping unconverged points. It escalates if no point passes.
This bounded search can miss narrow feasible intervals. It assumes one nominal
voltage level and series branches, and has no access to the scoring reference.
The continuous reference and final verdicts use separate pandapower solves.

## GB-PF 0.5 private multi-bus candidate

From the pinned checkout, run the builder with private paths outside the
public working tree. The seed file is created on the first run and kept
outside Git.

```sh
python -m scripts.build_multibus_candidate build "$PRIVATE_STAGING" --seed-file "$PRIVATE_SEED_FILE"
python -m scripts.build_multibus_candidate verify "$PRIVATE_STAGING/cases" "$PRIVATE_STAGING/edition.json"
```

The 32 cases cover radial and meshed networks of 4 to 8 buses. Each topology
and price direction contains two examples per binding constraint. The four
constraints are remote voltage, branch MVA, ramp and reserve or temporary
dispatch policy. Each case uses a different draw. The overlap check compares
blinded observations against the public multi-bus cases and previously
accepted cases in the same draw. This check is a screen for near-duplicates
under the documented feature thresholds.

The validator solves the initial operating point, checks the reference
against a denser fixed-point AC search, and tests setpoints 0.01 MW to either
side of the estimated boundary. It requires the intended constraint to
account for the failed setpoint. The manifest pins exact file hashes, the
framework revision, solver version and scoring protocol. The human review
status starts at candidate pending review.

## Native IEEE controller development

```sh
python -m scripts.ieee_probe --output reports/ieee
```

The probe loads pandapower case14, case_ieee30 and case118 with native PV
controls, transformer taps and shunts intact. It solves the initial state,
increases the first eligible generator by up to 5 MW, and solves again with
slack balancing. Flags identify buses outside their voltage bounds and lines
or transformers above 100 percent loading. Review initial flags separately
from newly flagged elements. These diagnostics do not establish feasibility
under reactive limits, economic optimality or an agent ranking.

For GridSFM, GraphKit or an RL policy, implement a callable and pass it to
`scripts.ieee_probe.replay(size, policy)`. The callable receives only the
initial `ieee-graph-v1` dictionary. Build node features from buses (positive
net demand), loads and generators. Connect line endpoints and transformer
HV/LV buses by native bus ID. IDs are local to each table. The feature view
is partial and the solver keeps the full native case. Return `None` for idle
or `{"generator_id": 0, "mw": 45.0}` for one absolute active-power target.
Only listed generators within their own bounds are accepted. The returned
JSON includes both snapshots for offline analysis. Feed only `before` to
inference. Model-specific feature mappings, weights and training remain open.
