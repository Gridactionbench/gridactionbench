# ADR-005: Oracle and observation separation

**Status:** In use

The Oracle (ground truth) and the Observation (what the agent sees) are separate objects. Evaluators receive both. Agents receive only the Observation.

Each scenario states how its Observation differs from its Oracle. The Observation is never derived by a generic "hide some fields" rule, because some cases need it to be wrong, not just incomplete.
