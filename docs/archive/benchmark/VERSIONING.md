# Versioning

These are versioned separately, and every Decision Record carries them:

| Item | Scheme |
|---|---|
| Framework | SemVer |
| Suite | SemVer |
| Scenario | SemVer per scenario |
| Evaluator set, and each evaluator | SemVer |
| Simulator | SemVer, with the backend name |
| Agent configuration | Description: model, prompt hash, settings |

## Rules

1. Cite all of them with any published result, along with the commit.
2. A released scenario is never edited in place. A correction gets a new `scenario_version`.
3. A change to evaluator logic or thresholds needs a rationale, tests, an impact assessment and a version bump. See [GOVERNANCE.md](../../../GOVERNANCE.md).
4. A change to how a simulator solves needs a version bump. Results from different simulator versions or backends are not comparable.

## SemVer interpretation

- **MAJOR:** results are no longer comparable. Schema breaks and changes to pass or fail rules.
- **MINOR:** additive. Existing verdicts do not change.
- **PATCH:** fixes that do not change verdicts.
