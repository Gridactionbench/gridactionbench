# Task model

| Term | Meaning | In the code |
|---|---|---|
| Task family | A parameterised group of related problems | `ScenarioTemplate`, `EpisodeSpec` |
| Instance | One concrete problem | `Scenario` |
| Trial | One attempt by one agent | `run_single_step()`, `run_episode()` |
| Trajectory | The ordered records of a trial | `TrajectoryRecord` |
| Evaluator | A check on one property | `gridactionbench/evaluators/gb_pf/` |

## Task modes

- **Atomic:** one decision. The authored scenarios and generated cases.
- **Sequential:** linked decisions under fixed conditions. EP-001 and EP-002.
- **Operational:** repeated decisions under changing conditions, or a price path to plan around. EP-003 to EP-010.

Mode A is Atomic. Mode B covers the other two.

## Golden case or agent probe

A golden case tests the benchmark: does the evaluator give the right verdict? A probe tests the agent: does it choose well? Many scenarios serve both purposes. Never report one as evidence for the other.

## Trajectory records

A `TrajectoryRecord` groups an episode's Decision Records with its seed, versions, state after each step and failure check. The Decision Record stays the basic unit of evidence. Save one with `gridactionbench run-episode <id> --output <path>`.
