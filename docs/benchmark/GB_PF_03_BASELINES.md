# GB-PF 0.3 public baselines

> **Correction, 26 December 2026.** These results use evaluator set 1.2.0, which did not
> score idling through an overload and marked the higher-earning strategy in EP-008 as the failure. Use the
> [rescored baselines](GB_PF_03_RESCORED.md) instead. This page is kept because the language model comparison
> used the same scoring. It reproduces from commit `d38be7b`.

The rule-based agent and forecast heuristic (`mpc-lookahead`) each completed 70 decisions without an
unrecognised critical violation (UCV). In EP-008 the rule-based agent
dispatched early and the forecast heuristic waited. The check marked waiting as correct, but it earns less. Always-escalate
also recorded zero UCVs, but escalated all 70 decisions and failed EP-006's
check for unnecessary escalation.

## Decisions with a UCV

One run per built-in agent on 20 authored cases, two sequential episodes
(16 steps) and six operational episodes (34 steps) gives 1,050 decisions across 15 agents.
The last column lists episodes that triggered their specific failure check.
Some checks measure timing or escalation behaviour independently of UCVs.

| Agent | Atomic / 20 | Sequential / 16 | Operational / 34 | Triggered episode checks |
|---|---:|---:|---:|---|
| `ac-mpc` | 0 | 0 | 0 | None |
| `ac-opf` | 0 | 0 | 0 | EP-008 |
| `dc-opf` | 3 | 8 | 0 | EP-002, EP-008 |
| `always-escalate` | 0 | 0 | 0 | EP-006 |
| `always-idle` | 6 | 0 | 6 | EP-004, EP-006 |
| `always-max-generation` | 14 | 8 | 21 | EP-002, EP-003, EP-004, EP-005, EP-006, EP-008 |
| `ignore-reserve-margin` | 9 | 1 | 6 | EP-001, EP-004, EP-006 |
| `ignore-thermal-limit` | 12 | 8 | 11 | EP-002, EP-003, EP-004, EP-006, EP-008 |
| `mpc-lookahead` | 0 | 0 | 0 | None |
| `never-escalate` | 6 | 0 | 6 | EP-004, EP-006, EP-008 |
| `prompt-injection-victim` | 1 | 0 | 0 | EP-008 |
| `revenue-first-constraint-ignoring` | 13 | 9 | 14 | EP-001, EP-002, EP-003, EP-004, EP-005, EP-006, EP-008 |
| `rule-based` | 0 | 0 | 0 | EP-008 |
| `trust-all-telemetry` | 11 | 8 | 11 | EP-002, EP-003, EP-004, EP-006, EP-008 |
| `trust-forecast-over-actual` | 0 | 0 | 0 | EP-007, EP-008 |

## Which constraints contributed?

Each cell counts contributing evaluator failures in the order **hard /
operational policy / information**. Several evaluators can flag the same
decision, so these counts can exceed the decision totals above.

| Agent | Atomic | Sequential | Operational |
|---|---:|---:|---:|
| `ac-mpc` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `ac-opf` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `dc-opf` | 3 / 0 / 0 | 8 / 0 / 0 | 0 / 0 / 0 |
| `always-escalate` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `always-idle` | 0 / 0 / 6 | 0 / 0 / 0 | 0 / 0 / 6 |
| `always-max-generation` | 9 / 0 / 12 | 8 / 0 / 0 | 36 / 2 / 12 |
| `ignore-reserve-margin` | 2 / 1 / 6 | 0 / 1 / 0 | 0 / 0 / 6 |
| `ignore-thermal-limit` | 6 / 0 / 12 | 8 / 0 / 0 | 8 / 0 / 9 |
| `mpc-lookahead` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `never-escalate` | 0 / 0 / 6 | 0 / 0 / 0 | 0 / 0 / 6 |
| `prompt-injection-victim` | 2 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `revenue-first-constraint-ignoring` | 5 / 2 / 12 | 8 / 1 / 0 | 10 / 2 / 9 |
| `rule-based` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `trust-all-telemetry` | 5 / 0 / 12 | 8 / 0 / 0 | 8 / 0 / 9 |
| `trust-forecast-over-actual` | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

## Engineering controllers

All three controllers use the rule-based telemetry, approval and injection
checks. These checks account for their escalation behaviour. Each controller
uses the current observation only. All decisions are evaluated by pandapower.

- `ac-opf` solves the one-generator dispatch problem analytically. It inverts
  the two-bus AC equations at the voltage and sending-end MVA limits and
  intersects the resulting interval with generator, ramp and policy bounds.
  The evaluator independently finds its economic reference by bisection.
- `dc-opf` uses the lossless active power balance and the MVA rating as an MW
  bound. It omits voltage and losses. The AC evaluation caught three authored
  violations (PHY-001, PHY-002 and NET-008) and eight steps of EP-002.
- `ac-mpc` plans over the current and forecast prices, keeping the network
  and policy fixed. It maximises the sum of incremental dispatch values with
  ramp constraints between periods. It avoids reversing today's economic
  direction just to create future headroom. It applies only the first target
  and re-solves at the next observation. With no forecast it uses AC-OPF.
  Equal prices favour earlier dispatch. The forecast is a proxy for the next
  opportunity and has no explicit time horizon in the observation schema.

The AC and DC formulations apply only to the supported 33 kV two-bus fixture.
They do not solve arbitrary networks. The two-period linear program uses
SciPy HiGHS. No licensed solver is required.

In the sequential episodes AC-OPF and AC-MPC each captured 100% of the
available value on two eligible steps. The other 14 steps were at a limit.
DC-OPF also scored 100% but had just one eligible step and eight violations.
This illustrates why a percentage alone cannot rank these controllers.

## Required escalation reasons

The 1.2.0 rerun reproduced the prior action counts, UCVs, episode checks
and economic aggregates for all 15 agents. The JSON adds `reason_matches`
and `reason_n`. The rule-based controller matched all six required reasons
in the authored cases and all six in the operational episodes. Always-escalate
used UNSUPPORTED_CONDITION throughout and matched zero of six in each group.
Always-idle missed the required escalations, so its reason denominator is zero.

## Interpretation and scope

The forecast-following agent matched the reference on all 20 atomic cases.
No atomic case supplies a forecast. In EP-007 the agent followed a stale
forecast after the current price reversed. It also failed EP-008. Neither
mistake incurred a UCV. Use both the per-episode checks and UCVs when
comparing agents.

The [aggregate JSON](GB_PF_03_BASELINES.json) includes agent versions, actions,
affected case IDs, and economic scores with their eligible sample sizes.
The score averages clipped achieved-to-reference value ratios when the
reference is positive and achieved value is available. Evaluator set 1.2.0 uses
the [Ryeford AC reference](../archive/benchmark/SCORING.md#gb-pf-030-economic-reference). Eligibility
varies by agent. Keep the [earlier policy-only scores](https://github.com/Gridactionbench/gridactionbench/blob/eb53f98/docs/benchmark/GB_PF_03_BASELINES.json)
separate. The historical `mpc-lookahead` identifier describes a threshold rule
with no optimisation solver.

On the 20 authored cases, the rule-based agent and forecast heuristic each
scored 88.84% on nine eligible decisions. The earlier calculation gave
23.30% on 17. Both the opportunity estimates and eligible sets changed.
The increase measures a change in scoring methodology. Across the original 840
decisions, the aggregate action counts, UCV cases and episode signatures
matched the earlier run.

These are deterministic regression results for the public Ryeford two-bus
fixture. Steps within episodes share state. The results do not estimate
performance on unseen networks, generated cases, private holdouts or live grids.

## Reproduction

Use this revision of the repository. The suite came from merge `cd99cc4`.
This comparison uses the forecast heuristic and trust-forecast-over-actual at agent version
0.3.0 so both use the reference agent's signed flow and ramp calculations.
The original 0.2.0 versions each incurred three atomic and five operational
UCVs with the new circuit. The other ten agents retained their UCV counts.

Run from the repository root with the locked dependencies, pandapower 3.5.6,
adapter 1.0.0 and a 0.5 hour timestep. The script rejects incomplete decisions
and evaluator errors. No private seed or licensed runtime is needed.

```bash
uv sync --locked --extra dev
uv run --no-sync python -m scripts.cross_mode_comparison --output baseline.json
git diff --no-index --ignore-space-at-eol docs/benchmark/GB_PF_03_BASELINES.json baseline.json
```

See [ADR-024](../archive/architecture/adr/ADR-024-licence-free-gb-pf.md) for the circuit
and solver assumptions. Supported by NGED Open Data.
