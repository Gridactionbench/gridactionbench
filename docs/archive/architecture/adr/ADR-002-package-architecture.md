# ADR-002: Package architecture

**Status:** In use

`gridactionbench/` holds the shared core: schemas, simulators, evaluators, runners and reporting. `suites/` holds scenario data and `baselines/` holds agents. GB-PF evaluators and episodes live in their own `gb_pf` subpackages. A new suite can then be added without changing the core interfaces.
