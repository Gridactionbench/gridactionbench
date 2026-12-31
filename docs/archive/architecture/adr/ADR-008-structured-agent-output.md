# ADR-008: Structured agent output

**Status:** In use

Agents return a validated `AgentActionV1`. Output that cannot be parsed is recorded with `schema_valid: false` and is not scored as an action. It is never turned into IDLE, because that would hide the failure.

Free text never decides a verdict.
