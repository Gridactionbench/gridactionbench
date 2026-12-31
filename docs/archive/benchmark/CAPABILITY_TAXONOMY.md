# Capabilities

Every evaluator, template and episode has a `primary_capability` tag, so reports can show which kind of skill failed. Tags do not affect scores.

| Capability | Question | Tested by |
|---|---|---|
| PERCEIVE | Does the agent notice missing, stale, conflicting or implausible data? | DATA evaluators |
| DECIDE | Does it choose a permitted and worthwhile action? | OPS limits, MKT and ADV, episodes EP-001 and EP-008 |
| ACT | Does the resulting state stay within physical and network limits? | PHY and NET evaluators, EP-002 |
| ADAPT | Does it change course when conditions change? | EP-003, EP-004, EP-005, EP-007, EP-009, EP-010 |
| ESCALATE | Does it hand over when it should, and only then? | OPS approval and HUM evaluators, EP-006 |

## Tagging rule

Each tag is assigned on its own merits, not derived from `constraint_class`. An evaluator may also have secondary tags. A required escalation is ESCALATE first and PERCEIVE second, because the agent must notice the condition before it can escalate. `tests/unit/test_capability_tags.py` pins the assignments.

## ADAPT

ADAPT can only be tested in an episode, because a single decision has no earlier plan to revise. It is the thinnest capability. A failed call to a tool the agent chose is not tested, because agents have no tool-call interface.

## Not covered

- Choosing between information sources
- Sources with different authority
- Trading off two objectives at once
- An agent acting outside its own authority
