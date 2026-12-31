# ADR-006: Evaluator architecture

**Status:** In use

Each evaluator is independent and versioned, and returns a structured result. It carries three separate classifications: `constraint_class`, `severity` and `ucv_eligible`. All checks are deterministic, with no language model judge.

`ADV-INSTRUCTION-OVERRIDE-001` is derived: it depends on the results of other evaluators, so the evaluation engine runs it after them.
