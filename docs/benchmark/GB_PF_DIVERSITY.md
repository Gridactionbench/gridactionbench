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

The [second sampling design](../../gridactionbench/scenarios/gb_pf/diverse.py)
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

The [screen](../../scripts/holdout_diversity.py) uses the blinded prompt's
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

This probe checks every bus because the existing GB-PF voltage evaluators
inspect only the dispatch bus. The probe is separate from the scored suite.
The current economic reference and analytic controllers remain two-bus only.
No agent scores or multi-bus holdout claims follow from this experiment.

At 0 MW in the radial case, the generator bus remains within limits at
0.94224 pu while the downstream bus falls to 0.93848 pu. Closing the
synthetic mesh link brings that downstream voltage to 0.94420 pu. The
5 MVA thermal variant overloads L12 at both 0 and 20 MW in opposite
directions. These are regression examples for the all-bus checks.
