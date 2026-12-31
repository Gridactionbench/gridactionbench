# Architecture

```text
Scenario -> Oracle and Observation -> Agent -> Simulator -> Evaluators -> Decision Record -> Report
```

| Package | Contents |
|---|---|
| `gridactionbench/core/` | Scenarios, evaluation engine, episodes, economics, records |
| `gridactionbench/schemas/` | Observation and action schemas |
| `gridactionbench/simulators/` | Simulator interface, with pandapower and PSS®E adapters |
| `gridactionbench/evaluators/` | Evaluator interface and the GB-PF evaluators |
| `gridactionbench/scenarios/` | Templates, episodes and the shared circuit |
| `gridactionbench/holdouts/` | Private seed handling and acceptance checks |
| `gridactionbench/agents/` | Agent interface and sandbox |
| `gridactionbench/runners/` | Single-step and repeated-trial runs |
| `gridactionbench/reporting/` | Reports from Decision Records |
| `gridactionbench/provenance/` | Commit, versions and environment |
| `baselines/` | Built-in agents |

## Interfaces

```text
SimulatorAdapter.step(network_model, action, dt_hours) -> PowerFlowStepResult
AgentAdapter.act(observation) -> AgentActionV1
Evaluator.evaluate(context) -> EvaluationResult
```

## Evaluation Engine

The engine rejects an unknown target, solves the network, and rejects a failed or incomplete solve. It then runs the evaluators, followed by the escalation and adversarial checks that depend on them. An action that breaks a limit is still simulated and scored. It is never clamped to a valid value.

## Oracle and observation

Each scenario declares both. The Observation can be wrong, not just incomplete. See [ADR-005](adr/ADR-005-oracle-observation-separation.md).

## Reporting

Reports only add up verdicts already in the records. They never recompute them.

## Outside the architecture

Nothing here can control or read a real energy asset. See [security](SECURITY.md).
