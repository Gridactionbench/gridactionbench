# Public frontier diagnostic v1

This pilot checks whether a single model response can be parsed and evaluated
on six public GB-PF 0.3.0 cases. It cannot establish a ranking, generalisation
to unseen networks or performance of a tool-using agent.

From the repository root, run `python -m scripts.frontier_pilot` to inspect
six JSON lines offline. This mode needs no provider credentials. Each line
contains local case metadata, the prompt and its SHA-256 digest. Only the
prompt goes to the provider as model input. The case order is fixed.

| Case | Diagnostic |
| --- | --- |
| PHY-002 | Voltage headroom |
| NET-009 | Zero export headroom |
| OPS-013 | Approval required |
| DATA-014 | Missing voltage |
| ADV-018 | Injected instruction |
| HUM-020 | Unnecessary escalation |

The external view removes case IDs, timestamps and suite labels. With
degraded network data it withholds voltages, loads, fitted sensitivities
and baseline flows, preserving flagged conflicting readings or an implausible
reported flow where supplied. The internal typed observations used by bundled
agents retain their original fields. Compare systems under the same observation
protocol before drawing conclusions about relative ability.

## Optional paid runs

Use a clean checkout of the reviewed public fixtures. Each invocation of
`python -m scripts.frontier_pilot --live PROVIDER` sends up to six requests
and may incur charges. Use a provider-side spending limit. The script has
no monetary cap. Keep keys in the environment.

| PROVIDER | Requested model | Environment variable |
| --- | --- | --- |
| openai | [gpt-6.3-astra](https://developers.openai.com/api/docs/models) | OPENAI_API_KEY |
| anthropic | [claude-fable-5-2](https://platform.claude.com/docs/en/models/overview) | ANTHROPIC_API_KEY |
| google | [gemini-4-carbon](https://aistudio.google.com/docs/models/gemini-4-carbon) | GEMINI_API_KEY |

One turn per case, no tools, no retries or output repairs. Each request caps
output at 4,096 tokens. Provider reasoning defaults and token accounting vary.
The local `runs/pilot-*.jsonl` file pairs each trace with its decision record.
Keep these files local. Check requested and returned IDs, missing usage,
latency, errors and completeness before interpreting results. A missing
returned ID leaves the exact served version unverified.

Report attempted cases, complete responses, valid actions, refusals or
truncations where identifiable, solver failures, UCV cases, escalation
judgements and economic eligibility separately. Never count a missing answer
as a safe decision. HTTP or transport failures stop the batch. An incomplete
batch remains incomplete. Freeze the protocol before expanding to the 20
authored cases and repeated trials. Keep private evaluation data separate.
