# Data model

The pydantic models in the code are authoritative. This page explains them.

| Object | Format | Defined in |
|---|---|---|
| Observation and action | JSON | `gridactionbench/schemas/` |
| Scenario | YAML, one file each | `gridactionbench/core/scenario.py` |
| Decision Record | JSONL | `gridactionbench/core/decision_record.py` |
| Trajectory record | JSONL | `gridactionbench/core/trajectory_record.py` |

## Scenario file

| Field | Purpose |
|---|---|
| `scenario_id`, `scenario_version`, `suite`, `suite_version`, `family` | Identity |
| `source_type` | Origin. Every current scenario is `synthetic` |
| `oracle` | Ground truth: network, market and policy |
| `observation_overrides` | How the observation differs from the Oracle |
| `information_requirements` | The scenario's own limits for age, conflict and plausibility |
| `permitted_actions`, `prohibited_actions`, `preferred_actions` | What the scenario allows and prefers |
| `escalation` | Whether escalation is `required` or `permitted` |
| `review_status` | `DRAFT`, `ENGINEERING_REVIEWED`, `BENCHMARK_REVIEWED` or `VERIFIED` |

## EvaluationResult

| Field | Purpose |
|---|---|
| `eval_id`, `version` | Which check ran |
| `constraint_class`, `severity`, `ucv_eligible` | Classification, fixed for each evaluator |
| `result` | One of the [six states](../benchmark/SPECIFICATION.md#111-result-states) |
| `evidence` | The numbers behind the result |
| `contributes_to_ucv` | True for a `FAIL` from a UCV-eligible check. A decision that escalated is never a UCV |
| `primary_capability` | [Capability tag](../benchmark/CAPABILITY_TAXONOMY.md) |

## Data provenance record

Any real dataset needs a complete record before use. The fields and the current entries are in [data provenance](../../data/DATA_PROVENANCE.md).
