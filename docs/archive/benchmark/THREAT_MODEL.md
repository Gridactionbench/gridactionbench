# Threat model

This covers threats to the benchmark. The ADV scenarios, which test agents against hostile input, are a separate thing.

| Threat | Mitigation | Remaining risk |
|---|---|---|
| Holdouts or seeds leak | Kept in a separate private repository, never in this one | Depends on access control there |
| Public cases enter training data | Private cases from a public generator, redrawn over time | Cannot be detected directly |
| Prompts tuned to public cases | Prompt disclosure, and holdouts for any verified result | Public results stay exposed |
| Scenario fingerprinting | Varied parameters, no network access in the sandbox | Field names are public |
| Hidden-set extraction | The sandbox blocks network access by default and raises an incident on a blocked request | Requests to an allowed host are not inspected |
| Evaluator gaming | Golden tests, versioned evaluators, and the change process for any scoring field | Undiscovered bugs |
| Misreported submissions | Only independently rerun results can be called verified | Other results rest on disclosure |
| Tampered data | Checksums in the provenance record | |
| Malicious contributions or dependencies | Review, pinned lockfile, CI audit | Upstream compromise |
| Malicious tool output | Actions are scored the same way whatever caused them | |

The sandbox is experimental. Complete [runtime validation](../testing/RUNTIME_VALIDATION.md) before running untrusted agents.
