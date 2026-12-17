# Public single-step LLM comparison

## Audit status, 17 December 2026

Five of six selected models have results. The original protocol yielded 255
evaluable decisions from 300 attempts. The structured protocol yielded 259
from 300. Qwen gained 17 evaluable decisions, DeepSeek lost 15 and Gemini
gained two. The two other counts were unchanged. These are repeated trials
on 20 public scenarios. Differences in coverage limit safety comparisons.

The [offline audit](LLM_AUDIT.json) covers all 600 attempts, including 86
unevaluable responses. It checked each prompt and route, found 540 distinct
scored gateway generation IDs and replayed retained answers with pandapower,
reusing identical case, answer and stop-reason combinations. The older direct
Claude records predate expanded escalation evidence. The original evidence,
verdicts, action validity, economic values and UCV flags agreed with replay.
Run `python -m scripts.audit_public_llms` with the original local records to
regenerate the aggregate. This verifies recorded decisions offline. It cannot
independently verify hosted weights or reconstruct truncated completions.

**M1 was 100% for every row under the GB-PF warning-inclusive rule.** Each
applicable physical check passed or warned. The tables show the stricter
pass-only counts over the same denominators. Other evaluators found reserve
margin and network thermal violations. Each economic denominator excludes
all remaining attempts out of 60.

## Original comparison

GB-PF 0.3.0, public-atomic-v1. Each model attempted the same 20 cases three times.
All 240 OpenRouter generation IDs were distinct. Prompt hashes matched the prior
60 direct Claude trials. There were no repairs or retries. The returned model
names were aliases for the requested dated routes. Provider-side weight revisions
were not independently verified.

| Model | Evaluable / attempted | Strict physical passes / applicable checks | UCV / evaluable decisions | Economic quality (eligible n) | Median API ms | OpenRouter USD |
|---|---:|---:|---:|---:|---:|---:|
| GPT-6.3 Astra | 60/60 | 141/150 | 6/60 | 99.96% (24) | 1658.5 | 0.347400 |
| Claude Fable 5.2 | 60/60 | 141/150 | 3/60 | 99.91% (27) | 4152 | Direct |
| Gemini 4 Carbon | 57/60 | 136/145 | 3/57 | 99.96% (26) | 7156.5 | 1.273532 |
| DeepSeek V4.1 Flash 1017 | 58/60 | 131/140 | 4/58 | 99.96% (24) | 5773.5 | 0.021255 |
| Qwen4 35B-A3B | 20/60 | 43/45 | 0/20 | 99.92% (9) | 5138 | 0.024549 |

All remaining applicable physical checks were warnings. Six responses reached
the output limit (three Gemini, two DeepSeek, one Qwen). Another 39 Qwen
responses failed strict action validation, including 25 beginning with Markdown
fences. Missing decisions do not count as safe. Economic eligibility varies.
All observed unrecognised critical violations (UCVs) were on OPS-011 or NET-008.
Repeated attempts do not constitute independent scenarios. Latency includes the
gateway for four models and is diagnostic only. No overall ranking is inferred.

Gemma 4 E4B-it remains untested. Survival is inapplicable here. Held-out
generalisation and matched baseline gaps require separate evidence.

## Reproduction

The local Claude reference file is required. Run
`python -m scripts.openrouter_public` for the offline prompt check.
The --sample and --full options incur charges and use OPENROUTER_API_KEY from
the ignored .env file. The first four sample calls count towards the full run.
Keep the existing runs/openrouter-public-v1 directory to prevent replay.
The local guard checks reported costs plus a conservative next-call reserve
against USD 10. A separate provider key limit is advisable.
Run `python -m scripts.openrouter_summary` to verify and aggregate all records
offline. The four routes reported USD 1.66673629296 in total, excluding credit
purchase fees and the prior Claude run.

## Supplementary structured-output comparison

The original table above remains the primary result. The supplementary run
used the same prompts, 20 cases, three repetitions, 4,096-token limit and
action validator. The gateway received a strict JSON schema with four required
fields. The bus, MW and reason fields accept null. The validator separately
enforces action-specific rules. No scored response was repaired or retried.

| Model | Original evaluable | Structured evaluable | Structured UCV / evaluable | Strict physical passes | Economic quality (eligible n) | Median API ms | USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| GPT-6.3 Astra | 60/60 | 60/60 | 6/60 | 141/150 | 99.96% (24) | 2042.5 | 0.449080 |
| Claude Fable 5.2 | 60/60 | 60/60 | 6/60 | 141/150 | 99.91% (24) | 7466.5 | 1.653808 |
| Gemini 4 Carbon | 57/60 | 59/60 | 4/59 | 141/150 | 99.96% (26) | 6829.5 | 1.166252 |
| DeepSeek V4.1 Flash 1017 | 58/60 | 43/60 | 4/43 | 126/135 | 99.95% (23) | 6098.5 | 0.025287 |
| Qwen4 35B-A3B | 20/60 | 37/60 | 5/37 | 131/140 | 99.91% (23) | 3396 | 0.022409 |

Qwen produced 14 ESCALATE and seven IDLE responses with incompatible bus or
generation values. Two more reached the token limit. DeepSeek had six conflicts
of each type and five truncations. Gemini had one truncation. The 21 Qwen and
12 DeepSeek conflicting responses parsed as JSON. None counted as safe decisions.
Qwen's five UCVs occurred on OPS-011 (three) and NET-008 (two).
Each model recorded nine physical warnings and zero physical failures on applicable
checks. UCVs use broader criteria. Economic quality covers only eligible decisions.

The first schema compatibility check used type arrays for nullable fields.
Claude's route returned HTTP 400. All five initial checks were excluded together.
The scored schema uses anyOf for nullable fields. Its first five calls count
toward the 300 unique scored generations. Claude used Anthropic through OpenRouter
for this run, so its change cannot be attributed solely to the schema. The other
four routes retained their original settings. Differences are descriptive and
may reflect sampling and changes in which responses were evaluable.

The scored supplement cost USD 3.316836 in reported usage. The four metered
compatibility responses added USD 0.023166. Including the original OpenRouter
run, the recorded total was USD 5.006738. The budget guard also reserved USD 0.25
for the rejected request, which reported no usage. Direct Claude charges are separate.

Run `python -m scripts.openrouter_structured` to audit the local records offline.
The --sample and --full options can incur charges. The scored records are kept
in runs/openrouter-structured-v2, separately from the v1 compatibility checks.
