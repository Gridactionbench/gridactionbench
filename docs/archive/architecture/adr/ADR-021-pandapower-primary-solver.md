# ADR-021: pandapower as the primary solver

**Status:** Accepted and implemented. PSS®E remains an optional backend

## Decision

- Use pandapower as the primary solver. It is open source and runs in CI, so every change is tested against a real solver.
- Keep PSS®E as an optional cross-check for licensed users.
- Record the backend in every Decision Record. Never pool results from different backends.
- Raise a neutral `SolverError` for any backend failure.
- If a scenario has no impedance data, raise an error. Never substitute a default.

## Findings that shaped the model

1. **The generator must be a PQ element (`create_sgen`).** A voltage-controlled machine holds its bus voltage fixed, so the voltage limits could never be tested.
2. **The old voltage sensitivity was unrealistic.** The fake PSS®E solver assumes 0.01 pu/MW, far above the solved value.
3. **Branch flow is not monotonic in output.** It is lowest where generation roughly meets local load, so a branch can bind when output rises and when it falls.

Solves are repeatable in one process. Small differences are possible across `numpy` and `scipy` versions, so the lockfile pins matter. Running in CI does not by itself prove numerical correctness.
