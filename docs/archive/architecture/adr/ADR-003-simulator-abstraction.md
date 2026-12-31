# ADR-003: Simulator abstraction

**Status:** Superseded by [ADR-018](ADR-018-psse-power-flow-adapter.md)

Simulators sit behind a two-method `SimulatorAdapter` interface: `step` and `validate_action`. That interface is still in use.

The original decision also limited v0.1 to a battery model with no power-flow solver. ADR-018 replaced that part.
