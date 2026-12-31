# GB-PF diversity and multi-bus cases

Tools for building holdout candidates and testing larger networks. None of this is used in the published results.

## Two-bus holdout candidates

```sh
python -m scripts.build_holdout_bank --edition 02 --previous-repository ../gridactionbench-evaluation
```

Run it from a clean checkout in a private environment. It creates a seed under `~/.gridactionbench/` and writes its output there. Keep both private. The result is a candidate for review, not an approved set.

Edition 02 keeps the 20 templates and varies output, capacity, load, ramp limits, prices, reserve levels and adversarial messages. It does not add new networks or unseen attack types.

Each candidate is screened against the public cases, the earlier edition and cases already chosen. Two cases in the same category are near matches when every difference is within these limits:

| Field | Limit |
| --- | ---: |
| Power, ramps, reserve and branch flow or rating | 0.05 MW or MVA |
| Voltage and conflicting readings | 0.001 pu |
| Telemetry age | 10 seconds |

The limits are a design choice, not a test of independence.

## Public three-bus development bank

```sh
gridactionbench run suites/gb_pf/v0_4/scenarios --agent ac-search --simulator pandapower
gridactionbench run suites/gb_pf/v0_4/scenarios --agent rule-based --simulator pandapower
```

Six synthetic cases: three circuits (radial, mesh and a tighter thermal limit), each at +80 and -80 GBP/MWh. They are paired, so treat them as regression cases. `python -m scripts.build_multibus` regenerates them. `python -m scripts.multibus_pilot` solves each circuit at three setpoints. See the [economic reference](SCORING.md#gb-pf-040-development-reference).

| Controller | Critical violations | Economic quality | Eligible decisions |
| --- | ---: | ---: | ---: |
| ac-search | 0/6 | 99.7% | 6/6 |
| rule-based | 3/6 | 100.0% | 3/6 |

The rule-based agent was written for two buses. It missed the downstream voltage limit in one case and the thermal limit in two. These figures were reproduced with evaluator set 4.0.0 on 31 December 2026.

`ac-search` solves the network from the observed impedances, then searches back from the preferred setpoint in 100 steps. It escalates if no setpoint passes. It can miss a narrow feasible range, and it cannot see the scoring reference.

## Private multi-bus candidate

```sh
python -m scripts.build_multibus_candidate build "$PRIVATE_STAGING" --seed-file "$PRIVATE_SEED_FILE"
python -m scripts.build_multibus_candidate verify "$PRIVATE_STAGING/cases" "$PRIVATE_STAGING/edition.json"
```

It builds 32 radial and meshed cases of 4 to 8 buses. Each case is limited by remote voltage, branch rating, ramp, or a reserve or temporary limit. The validator checks each reference with a second AC solve and tests setpoints 0.01 MW either side of the limit.

## IEEE network probe

`python -m scripts.ieee_probe --output reports/ieee` loads pandapower's 14-, 30- and 118-bus cases, raises one generator by up to 5 MW and reports any limit crossed. To try another policy, pass a callable to `scripts.ieee_probe.replay(size, policy)`. It is a diagnostic, not a score.
