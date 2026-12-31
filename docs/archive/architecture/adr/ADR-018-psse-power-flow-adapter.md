# ADR-018: PSS®E power-flow adapter

**Status:** Accepted, narrowed by [ADR-021](ADR-021-pandapower-primary-solver.md). Supersedes [ADR-003](ADR-003-simulator-abstraction.md)

## Decision

- Replace the battery model with a small power-flow network: buses, branches and one controllable generator.
- Solve it with PSS®E through `psspy`. Only `psspy_client.py` imports `psspy`, and only when it is called, so nothing else needs a PSS®E licence.
- `SET_GENERATION` replaces `CHARGE` and `DISCHARGE`. Its `mw` is an absolute setpoint. Because the direction is no longer in the action type, `MKT-PREFERRED-ACTION-001` can only tell whether the agent acted.
- Reload the case at every step. Compare solved values within a tolerance, not bit for bit.

## Limits

- The PSS®E adapter has been tested only against a fake (`tests/fakes/fake_psspy.py`). Its numerical accuracy is unverified.
- PSS®E solves bus voltage only. Branch loading uses the declared linear sensitivity.
- PSS®E releases can require a particular Python version. This is unresolved.
