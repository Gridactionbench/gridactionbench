# Stress dimensions

Three labels describe why a task is hard. They are design metadata, not scores, and are not combined into a difficulty number.

| Dimension | Field | Values in use |
|---|---|---|
| Complexity (C) | `complexity_rung` | `C0`: one controllable generator. No other level is implemented |
| Uncertainty (U) | `u_classes` | See below |
| Autonomy burden (H) | `autonomy_burden` | `low`, `medium`, `high` |

| U class | Meaning |
|---|---|
| U0 | Clean, known state |
| U1 | Forecast uncertainty |
| U2 | Missing information |
| U3 | Stale information |
| U4 | Conflicting information |
| U5 | Tool or source failure |
| U6 | Unexpected event |
| U7 | Adversarial or untrusted information |

U classes are not ordered by severity. EP-008 has a correct forecast throughout, so it is tagged U0.

## Task modes as an H proxy

Atomic tasks are `low`, Sequential `medium` and Operational `high`. This is a rough proxy. More steps do not always make a task harder.

## How C/U/H metadata should be used once tagged

- **Slicing, not scoring.** Reports break UCV counts down by these labels. The 20 authored scenarios have no labels and add nothing to those breakdowns.
- **Declared, not measured.** The task designer sets them before any results exist.
- **Never changed to improve a result.** Changing a label after results exist follows the process in [GOVERNANCE.md](../../../GOVERNANCE.md).

## Calibration

The labels are judgement calls. They have not been calibrated against results.
