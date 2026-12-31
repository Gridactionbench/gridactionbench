# Submission rules

There is no submission service. These rules apply to anyone publishing a GridActionBench result.

**Reference Track.** Only the agent varies. The versions, scenario protocol, observation, action schema and any tool budget stay fixed. No extra retrieval or tools.

**Extended Track.** Extra tools, context, simulators or agents are allowed. State everything that was added. Never compare the two tracks directly.

## Disclose

- Model provider, model ID and version
- Prompt or policy configuration, and its hash
- Temperature and other sampling settings
- Tools and retry strategy
- Number of trials, and the full distribution
- Seeds, commit, date and environment

A result that leaves any of these out is a Local Result. See the [result categories](PUBLIC_PRIVATE_POLICY.md#result-categories).

## Not allowed

- Tuning against private holdouts
- Reporting only the best of several trials
- Leaving out UCV counts or any other dimension
- Presenting a Local Result as verified
