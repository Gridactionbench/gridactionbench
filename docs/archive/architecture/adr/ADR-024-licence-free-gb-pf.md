# ADR-024: Licence-free GB-PF

**Status:** Accepted and implemented. Completes ADR-021

## Decision

- pandapower is the default for authored cases, templates, episodes and holdout acceptance. `--simulator psse` stays available.
- A missing solver raises an error. Another backend is never substituted.
- Agreement with the fake PSS®E solver is no longer required, because the fake's voltage sensitivity is about 25 times too high.
- Every case uses the Ryeford circuit from [ADR-023](ADR-023-real-gb-circuit-data.md). Supported by NGED Open Data.

`gridactionbench/scenarios/gb_pf/circuit.py` sets the slack voltage and derives signed branch flows from the AC solution. The local slopes shown to agents are hints. Scoring uses the solved network.

## Limits

- The suite measures different decisions on one circuit. It cannot show that results carry over to other networks.
- Loads, dispatch, slack voltage, connection limits and events are synthetic.
- The golden tests compare voltages and flows with a separate two-bus calculation that uses the same inputs.
