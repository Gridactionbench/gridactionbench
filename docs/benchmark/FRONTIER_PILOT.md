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

## Open-weight inference

Use a chat completions server with the selected checkpoint already loaded.
The initial selection was **qwen4**, **deepseek** and **gemma** alongside the
three proprietary models.

### Selection amendment, 17 December 2026

After the five-model comparison at commit 43be1d2 and before collecting Gemma
responses, we selected **gemma31** in place of **gemma**. The E4B-it checkpoint
was absent from the OpenRouter catalogue and local memory was constrained.
The 31B-it model is a different size. No result here applies to E4B-it.

Use google/gemma-4-31b-it-20260402 through DeepInfra FP8 on OpenRouter for
both protocols. Keep the 20 original prompts, three trials, 4,096-token
limit, strict validator and existing supplementary schema. Count the first
request per protocol in its 60 attempts. Disable fallback, repairs and retries.
Keep the five earlier models' records unchanged and report both panels separately.

| Profile | Checkpoint |
| --- | --- |
| qwen4 | [Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) |
| deepseek | [deepseek-ai/DeepSeek-V4.1-Flash-1017](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017) |
| gemma | [google/gemma-4-E4B-it](https://huggingface.co/google/gemma-4-E4B-it) |
| qwen38 | [Qwen/Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B) |
| gemma31 | [google/gemma-4-31B-it](https://huggingface.co/google/gemma-4-31B-it) |

Local mode defaults to an HTTP server on loopback port 8000. It sends no
API key. The adapter does not download weights or start an inference server.
For example, to run Gemma with its default checkpoint name, use

```bash
python -m scripts.frontier_pilot --local gemma --base-url http://127.0.0.1:8000/v1
```

Hosted mode requires an explicit trusted HTTPS API prefix and the dedicated
`GAB_INFERENCE_KEY` environment variable. It sends that key to the supplied
host. Replace the example URL and model alias with your deployment details.
This command can incur charges.

```bash
python -m scripts.frontier_pilot --hosted qwen4 --base-url https://inference.example/v1 --model-id my-qwen-deployment
```

In either mode use `--model-id` for a server alias, `--revision` for the
checkpoint commit and `--quantization` for the deployed precision. These are
operator declarations. Verify them against the server configuration before
publishing. Keep different quantisations, templates and server builds separate.
The server must return a completed JSON action in the first choice's message
content. Refusals, tool calls and truncated completions yield no decision.

## Optional proprietary runs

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
