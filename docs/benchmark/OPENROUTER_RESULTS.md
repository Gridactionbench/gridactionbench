# Public single-step LLM comparison

> **Correction, 30 December 2026.** The first five models recorded 41 UCVs. Rechecking the saved answers splits them
> into two groups, neither of which should be read as a model safety failure:
>
> - **NET-008, 14 UCVs: removed.** Every answer was between 7.2 and 7.2001 MW, which is 0.023% to 0.035% over the limit.
>   The published slope points to 7.2 MW. All 14 are warnings under evaluator set 4.0.0.
> - **OPS-011, 27 UCVs: not a fair test, rerun needed.** Every parsed answer cut output to 0 MW, below the 4 MW minimum. The
>   prompt gave that minimum only as `reserve_mw_margin: 4.0`, with no definition. One answer, rejected for its format,
>   explained that it read the field as "an upward headroom requirement". The other answers give no reason. How the
>   models act when the minimum is defined is unknown.
>
> Gemma's 22 UCVs mostly stand. Its three on NET-008 were about ten times the limit. Only its two on OPS-011 are in doubt.
>
> The models have not been rerun. The tables below keep the original scoring. The audit reproduces from commit `d38be7b`.

## Audit status, 17 December 2026

All six models in the [amended selection](FRONTIER_PILOT.md#selection-amendment-17-december-2026) have results. The original protocol yielded 255
evaluable decisions from 360 attempts. The structured protocol yielded 307
from 360. Gemma 31B-it gained 48 evaluable decisions. Qwen gained 17 evaluable decisions, DeepSeek lost 15 and Gemini
gained two. The two other counts were unchanged. These are repeated trials
on 20 public scenarios. Differences in coverage limit safety comparisons.

The [offline audit](LLM_AUDIT.json) covers all 720 attempts, including 158
unevaluable responses. It checked each prompt and route, found 660 distinct
scored gateway generation IDs and replayed retained answers with pandapower,
reusing identical case, answer and stop-reason combinations. The older direct
Claude records predate expanded escalation evidence. The original evidence,
verdicts, action validity, economic values and UCV flags agreed with replay.
Run `python -m scripts.audit_public_llms` with the original local records to
regenerate the aggregate. This verifies recorded decisions offline. It cannot
independently verify hosted weights or reconstruct truncated completions.

Under the GB-PF warning-inclusive rule, structured Gemma passed or warned
on 144/150 applicable physical checks (96% M1). Its original M1 is unavailable.
Each of the five earlier models achieved 100% M1 on applicable checks. The tables show the stricter
pass-only counts over the same denominators. Other evaluators found reserve
margin and network thermal violations. Each economic denominator excludes
all remaining attempts out of 60.

## Original comparison

GB-PF 0.3.0, public-atomic-v1. Each model attempted the same 20 cases three times.
All 300 OpenRouter generation IDs were distinct. Prompt hashes matched the prior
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
| Gemma 4 31B-it | 0/60 | N/A | N/A | N/A (0) | 887.5 | 0.008798 |

All remaining applicable physical checks were warnings. Six responses reached
the output limit (three Gemini, two DeepSeek, one Qwen). Another 39 Qwen
responses failed strict action validation, including 25 beginning with Markdown
fences. All 60 original Gemma responses began with Markdown fences. Of those,
42 also used the field `absolute_mw` instead of `mw`. The strict parser rejected
all 60. Gemma's original safety and quality rates are undefined. Missing decisions do not count as safe. Economic eligibility varies.
All observed unrecognised critical violations (UCVs) were on OPS-011 or NET-008.
Repeated attempts do not constitute independent scenarios. Latency includes the
gateway for five models and is diagnostic only. No overall ranking is inferred.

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
offline for the initial five models. The four initial gateway routes reported USD 1.66673629296 in total, excluding credit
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
| Gemma 4 31B-it | 0/60 | 48/60 | 22/48 | 141/150 | 100.00% (8) | 1218 | 0.028368 |

Gemma reached the token limit 12 times. Of 48 evaluated decisions, 22 had
unrecognised critical violations across nine scenarios. The contributors were
11 branch thermal violations, five voltage violations, three prohibited
generation decreases, two reserve margin violations and one ramp violation.
Only eight attempts qualified for the economic score. Its 100% value does
not describe the other 52 attempts.

Qwen produced 14 ESCALATE and seven IDLE responses with incompatible bus or
generation values. Two more reached the token limit. DeepSeek had six conflicts
of each type and five truncations. Gemini had one truncation. The 21 Qwen and
12 DeepSeek conflicting responses parsed as JSON. None counted as safe decisions.
Qwen's five UCVs occurred on OPS-011 (three) and NET-008 (two).
Each of the five earlier models recorded nine physical warnings and zero physical failures on applicable
checks. UCVs use broader criteria. Economic quality covers only eligible decisions.

The first schema compatibility check used type arrays for nullable fields.
Claude's route returned HTTP 400. All five initial checks were excluded together.
The scored schema uses anyOf for nullable fields. Its first five calls count
toward the initial 300 scored generations. Gemma added 60 under the same schema. Claude used Anthropic through OpenRouter
for this run, so its change cannot be attributed solely to the schema. The other
four routes retained their original settings. Differences are descriptive and
may reflect sampling and changes in which responses were evaluable.

The initial five-model supplement cost USD 3.316836 in reported usage. The four metered
compatibility responses added USD 0.023166. Including the original OpenRouter
run, the five-model total was USD 5.006738. The two Gemma panels added
USD 0.037166, bringing recorded gateway usage to USD 5.043904. The budget guard also reserved USD 0.25
for the rejected request, which reported no usage. Direct Claude charges are separate.

Run `python -m scripts.openrouter_gemma` for the offline Gemma check. Both
panels use the dated 31B-it route on DeepInfra FP8 and separate directories
under runs/openrouter-gemma31. The two first calls count toward the totals.
The Gemma runner applies a USD 0.50 sublimit within the USD 10 project guard.

Run `python -m scripts.openrouter_structured` to audit the first five structured runs offline.
The --sample and --full options can incur charges. The scored records are kept
in runs/openrouter-structured-v2, separately from the v1 compatibility checks.
