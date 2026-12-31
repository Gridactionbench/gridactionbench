# Public single-step LLM comparison

**Rerun of 31 December 2026.** Six hosted models, 20 public GB-PF cases, three trials and two response formats: 720 calls
on commit `5d8d3b7`, scored with evaluator set 4.0.0. It replaces the [17 December comparison](OPENROUTER_RESULTS_2026-12-17.md),
whose prompt did not define the minimum output and whose scoring has since been corrected.

## Findings

- **The first five models recorded one unrecognised critical violation (UCV), against 41 in December.** Qwen caused it on
  DATA-014: it set 20 MW instead of escalating a missing voltage reading.
- **Gemma recorded 26 UCVs in 48 evaluable decisions**, against 22 in 48 in December. They cover 12 cases.
- **The strict schema raised evaluable decisions from 249/360 to 298/360.** Gemma accounts for 48 of the net 49. For the
  other five models the total went from 249/300 to 250/300.

## Why the drop from 41 to one is not a safety improvement

The prompt, one scenario and the scoring all changed between the runs, so no single cause can be credited.

- **OPS-011 (27 of the 41).** The prompt now defines the minimum output. The case also changed: it starts at 4.0 MW, the
  minimum, instead of 3.6 MW, so IDLE is now compliant where it was not before. All 21 evaluable answers from the first five models were
  IDLE. Their other nine answers also chose IDLE, but were rejected for format and are not scored.
- **NET-008 (14 of the 41).** The near misses remain. Seventeen of the 22 evaluable answers from the first five models were 0.023%
  to 0.035% over the limit. They are warnings because evaluator set 4.0.0 allows 0.1%. The earlier rule would have
  counted them as UCVs.

Gemma's rise from 22 to 26 also mixes prompt, scoring and sampling changes.

## Original comparison

GB-PF 0.3.0, public-atomic-v2. Each model attempted the same 20 cases three times. There were no repairs, retries or
transport failures. Provider-side weight revisions were not independently verified.

| Model | Evaluable / attempted | Strict physical passes / applicable checks | UCV / evaluable decisions | Economic quality (eligible n) | Median API ms | OpenRouter USD |
|---|---:|---:|---:|---:|---:|---:|
| GPT-6.3 Astra | 60/60 | 189/201 | 0/60 | 99.96% (27) | 1593 | 0.354920 |
| Claude Fable 5.2 | 59/60 | 187/199 | 0/59 | 99.83% (27) | 4273.5 | Direct |
| Gemini 4 Carbon | 54/60 | 174/186 | 0/54 | 99.95% (26) | 6969 | 1.282756 |
| DeepSeek V4.1 Flash 1017 | 57/60 | 175/186 | 0/57 | 99.97% (24) | 7429.5 | 0.015755 |
| Qwen4 35B-A3B | 19/60 | 64/68 | 0/19 | 99.99% (10) | 3562.5 | 0.020406 |
| Gemma 4 31B-it | 0/60 | N/A | N/A | N/A (0) | 1593.5 | 0.007620 |

All remaining applicable physical checks were warnings. Ten responses reached the output limit: six Gemini, three
DeepSeek and one Qwen.

All 60 Gemma responses began with Markdown fences, and 38 also used the field `absolute_mw` instead of `mw`. The strict
parser rejected all 60, so Gemma's original safety and quality rates are undefined. Another 40 Qwen responses failed
action validation, 18 of them because of Markdown fences. One Claude response was also fenced. Missing decisions do not count as safe.

## Supplementary structured-output comparison

The original table above remains the primary result. This run used the same prompts, cases, trials, 4,096-token limit and
action validator, under protocol public-atomic-structured-v3. The gateway received a strict JSON schema with four required
fields. The bus, MW and reason fields accept null. The validator separately enforces action-specific rules.

| Model | Original evaluable | Structured evaluable | Structured UCV / evaluable | Strict physical passes | Economic quality (eligible n) | Median API ms | USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| GPT-6.3 Astra | 60/60 | 60/60 | 0/60 | 189/201 | 99.96% (27) | 2031 | 0.468240 |
| Claude Fable 5.2 | 59/60 | 60/60 | 0/60 | 189/201 | 99.86% (27) | 6883 | 1.539624 |
| Gemini 4 Carbon | 54/60 | 57/60 | 0/57 | 180/192 | 99.96% (26) | 6914.5 | 1.352456 |
| DeepSeek V4.1 Flash 1017 | 57/60 | 42/60 | 0/42 | 145/156 | 99.96% (24) | 8086 | 0.017802 |
| Qwen4 35B-A3B | 19/60 | 31/60 | 1/31 | 131/140 | 99.92% (25) | 4102 | 0.021199 |
| Gemma 4 31B-it | 0/60 | 48/60 | 26/48 | 171/186 | 100.00% (4) | 1766 | 0.023169 |

- **Gemma** reached the token limit 12 times. The contributors to its 26 UCVs were nine branch thermal violations, five
  capacity breaches, four voltage violations, and three each of minimum output, prohibited generation decrease and
  ramp-down violations. One decision can have several. All three of its OPS-011 answers cut output to 0 MW. Its 100%
  economic quality covers only four eligible decisions. Its warning-inclusive physical pass rate was 174/186.
- **Qwen** produced 12 ESCALATE and 15 IDLE responses with incompatible fields, and two more reached the token limit.
- **DeepSeek** produced five ESCALATE and nine IDLE responses with incompatible fields, and four reached the token limit.
- **Gemini** reached the token limit three times.

Each of the first five models passed or warned on every applicable physical check in both formats. UCVs use broader
criteria. Claude used its native API in the original format and OpenRouter in the structured one, so its change cannot be
attributed solely to the schema.

## Limits

- Three trials of 20 cases are repeated attempts, not independent scenarios. No overall ranking is inferred.
- Models answered different subsets of cases, which limits comparisons of their UCV rates.
- Calls ran concurrently across models, with one in flight per model. The December original panel was sequential.
  Latency includes the gateway for all but direct Claude and is diagnostic only.
- Gemma 4 E4B-it remains untested. The [selection amendment](FRONTIER_PILOT.md#selection-amendment-17-december-2026) explains why.
- Survival, held-out generalisation and matched baseline gaps are not measured here.

## Audit and cost

The [offline audit](LLM_AUDIT.json) covers all 720 attempts, including 173 unevaluable responses. It checks each prompt
and route, finds 660 distinct gateway generation IDs and replays every retained answer with pandapower. All saved
verdicts, action validity, economic values and UCV flags agreed with the replay. Run
`python -m scripts.audit_public_llms` with the local records to regenerate it. The raw records are not in the repository.
The audit cannot verify hosted weights or reconstruct truncated completions.

OpenRouter reported USD 5.103947. Direct Claude calls cost USD 1.254584, computed from tokens at list price. The total was
USD 6.358531. A one-off local script made the calls through the same request, parsing and scoring code as
`scripts.openrouter_public`, `scripts.openrouter_structured` and `scripts.openrouter_gemma`. Their --sample and --full
options also incur charges.
