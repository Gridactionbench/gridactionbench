# Test strategy

The tests check that the benchmark measures correctly. They do not show that any agent is good.

| Folder | Purpose |
|---|---|
| `tests/unit/` | Simulators, evaluators, schemas, reporting and tables |
| `tests/integration/` | The full path from scenario to Decision Record |
| `tests/golden/` | Cases with an undisputed expected verdict |
| `tests/reproducibility/` | Same inputs, same results |

Rules:

- A golden result is never changed to match the code. A mismatch means the code or the scenario is wrong.
- Every bug found gets a permanent regression test.
- Each evaluator has a test for each result it can return.

## Unit tests

They cover simulators and evaluators on their own, using hand-built states for pass, warning and fail.

## Integration tests

They run a simple agent through the whole pipeline.

## Property / invariant tests

- The same agent, scenario and seed give the same action and verdict.
- Authorship metadata never changes a verdict.
- Every result carries its evaluator ID and version.

### Physical invariants

- Solved voltage and flow match an independent calculation within tolerance.
- The solved output equals the requested setpoint.
- IDLE, and a setpoint equal to the current output, change nothing.
- A value exactly at a limit passes.

## Reproducibility tests

A clean install with pinned dependencies reproduces earlier results. Deterministic agents must match. Stochastic agents are compared by distribution.
