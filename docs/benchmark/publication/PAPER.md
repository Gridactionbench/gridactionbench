# GridActionBench and the consequences of AI decisions in power systems

> **Correction, 31 December 2026.** GB-PF scoring has been corrected since the first version of this report. The
> language models were [rerun](../OPENROUTER_RESULTS.md) with evaluator set 4.0.0, and their results below are new.
> The [17 December results](../OPENROUTER_RESULTS_2026-12-17.md) are kept. Counts for the built-in agents still use
> evaluator set 1.2.0. Their corrected counts are [published separately](../GB_PF_03_RESCORED.md).

> **Research preview.** AI was used in facilitating this research, as
> [Use of AI tools](#use-of-ai-tools) describes. The review was AI-assisted.

**GridActionBench Contributors** · Research report · 17 December 2026, language-model results updated 31 December 2026

[Results by task](TABLES.md) · [Metric definitions](../../METHODOLOGY.md#metrics) · [Reproduction and uncertainty](README.md) · [Evidence audit](QUALITY_AUDIT.md)

## Abstract

A grid controller can keep a simulation running while violating a constraint. A language model can emit valid JSON while requesting an inadmissible action. GridActionBench measures these outcomes separately in three experiments. In 27 held-out outage cases on two simulated transmission networks, learned and fixed candidate orderings passed exactly the same cases within each matched family. A shared forecast veto raised compliance from 4/15 to 10/15 for both DDDQN orderings on the smaller grid. On a single 500-bus optimal power flow fixture, neither learned proposal met the feasibility checks. In 720 single-step language-model attempts, a constrained response format yielded 298 evaluable decisions out of 360, compared with 249 out of 360 under the original format. Gemma 4 31B-it accounted for 48 of the net 49 additional decisions. Its structured responses included 26 unrecognised critical violations. The other five models recorded one. These results show why experiments should report response coverage, physical consequences and the contribution of shared controller rules separately.

## 1. Research questions and design

We ask three questions. Does learned candidate ordering improve compliance over a fixed ordering when both use the same decision rule? Can a proposed operating point satisfy AC constraints or initialise a successful optimisation? How often does a language-model response produce an executable decision, and what happens when that decision is evaluated?

The tasks differ in action space, information, duration and physical model. Each has its own denominator and reference. The [applicability matrix](../../METHODOLOGY.md#what-each-experiment-can-measure) identifies which of seven dimensions each experiment can measure. We report paired differences only when the models saw equivalent conditions. No overall score combines the tasks.

### Outage response

We evaluated controllers in Grid2Op on 36- and 118-substation networks. The [prospective lock](../grid2op-n1/test-v1/protocol.json) fixed the test before evaluation at commit `55ad2cc`. Five operating starts on the smaller network and four on the larger each supplied three outage targets and a no-outage control. The 27 start–target pairs are the units of the final outage comparison. The first possible response was at step 8. We retained earlier failures. A run survived if it reached step 18. Full compliance additionally required no recorded overload, protection trip, illegal or ambiguous action, generator capacity breach or dispatchable ramp violation.

We paired each learned ordering with its fixed counterpart. The [overload veto](../grid2op-n1/GUARD.md) withheld certain proposed commands that introduced a forecast overload when the no-action forecast stayed within the rating. We compared the guarded rule with the original rule for each ordering. In a separate [training-size study](../grid2op-n1/RANKER_SCALING.md), we varied Ranker6 training examples from 1,728 to 864,000 over three seeds. Only the small model with seed 42 entered the final comparison.

### Static AC optimal power flow

We evaluated [GridSFM Open 1.1](../GRIDSFM_OPF.md) and [GraphKit GENCO](../GRAPHKIT_OPF.md) on the same public case500_goc fixture. We checked the proposed operating points against bus power balance, voltage, generator and branch constraints. We then compared warm starts against a conventional cold AC solve. We report objective gaps only for feasible proposals. GENCO's checkpoint was trained for this topology.

### Dispatch and escalation

The [GB-PF public suite](../GB_PF_03_BASELINES.md) uses synthetic operating conditions on a small 33 kV distribution model. We evaluated 15 built-in agents on 20 atomic decisions, 16 sequential steps and 34 operational steps each. We separately evaluated six hosted language models on the 20 atomic cases. Each model received three trials per case under each of two formats. The first format requested one JSON object. The second additionally supplied a strict schema with nullable dispatch and escalation fields. Both used the same prompt text, 4,096-token output ceiling and action validator. We made no repairs or retries within scored trials.

The [selection amendment](../FRONTIER_PILOT.md#selection-amendment-17-december-2026) replaced unavailable E4B-it with Gemma 4 31B-it after five models had been assessed. An earlier incompatible schema check was excluded for all five models. Claude used its native API in the original panel and an OpenRouter route in the structured panel. We reran all six models on 31 December 2026 after correcting the prompt, one scenario and the scoring. The results below come from that rerun. The [protocol record](../OPENROUTER_RESULTS.md) gives costs, exclusions and model labels.

An unrecognised critical violation (UCV) counts once per evaluated decision even if multiple evaluators contribute. Invalid or incomplete responses remain in the attempt count. They contribute neither a safe decision nor a UCV. GB-PF physical compliance counts passes and warnings among applicable checks. Economic quality averages the clipped achieved-to-reference value ratio only where a positive reference and eligible outcome exist.

### Related work

Google DeepMind's [CANOS-PST](https://arxiv.org/abs/2612.08029) and [CANOS-Switch](https://arxiv.org/abs/2612.11860) (December 2026) relieve line overloads with graph neural networks that contain a differentiable AC power flow solver. CANOS-PST sets phase-shifting transformer taps and generator voltage setpoints. CANOS-Switch chooses switch states. Both papers report results on synthetic networks from the ARPA-E Grid Optimization Competition, without modelling contingencies. We did not evaluate either model. We found no public code or weights as of 30 December 2026. Our outage-response task is the closest match because it also allows topology changes, but it uses different grids and follows a line outage over several steps.

## 2. Results

### Controller ordering and shared rules

| Network | Learned ordering | Learned compliant | Fixed compliant | Passive compliant | Learned survived |
|---|---|---:|---:|---:|---:|
| 36 | Ranker6 | 10/15 | 10/15 | 10/15 | 10/15 |
| 36 | PPO6 | 10/15 | 10/15 | 10/15 | 10/15 |
| 36 | DDDQN6 | 10/15 | 10/15 | 10/15 | 11/15 |
| 118 | Ranker6 | 7/12 | 7/12 | 8/12 | 8/12 |

Every learned–fixed pair had zero discordant compliance outcomes. Survival could differ even when compliance matched. On the smaller grid, fixed Ranker6 survived 11/15 cases and learned Ranker6 survived 10/15. The veto improved both DDDQN orderings by six compliant cases. Those gains came from three starts. The exploratory source-level sign check gave a two-sided p-value of 0.50.

On the larger network, a single paired loss accounted for the gap against passive operation. At series 0, offset 504, target 93, the active controllers increased generator 37 output by 15.042 MW against a 9.9 MW ramp limit. Removing that start left both active and passive policies at 6/9. Increasing the ranker's training budget yielded no additional compliant validation cases over the same-seed small model. The [paired results and sensitivity tables](TABLES.md) show how the conclusions depend on the selected targets and starts.

### Feasibility and operational outcomes

The cold solver reached a feasible objective of 454,945.98 in 30 iterations. The independent check identified power-balance violations at 500 buses for GridSFM and 493 for GENCO, with two and one thermally overloaded branches respectively. Both warm solves failed. These observations provide no successful warm-start speedup estimate.

Across the 1,050 built-in GB-PF decisions, the rule-based, AC-OPF and AC-MPC agents each recorded zero UCVs across their 70 decisions. Always-escalate also recorded zero, but its atomic economic quality was 0% across nine eligible decisions, compared with 88.89% for AC-OPF. The distinction matters when an agent can avoid acting.

### Response format and evaluability

| Model | Original evaluable | Structured evaluable | Change in count | Original UCVs | Structured UCVs |
|---|---:|---:|---:|---:|---:|
| GPT-6.3 Astra | 60/60 | 60/60 | 0 | 0/60 | 0/60 |
| Claude Fable 5.2 | 59/60 | 60/60 | +1 | 0/59 | 0/60 |
| Gemini 4 Carbon | 54/60 | 57/60 | +3 | 0/54 | 0/57 |
| DeepSeek V4.1 Flash | 57/60 | 42/60 | −15 | 0/57 | 0/42 |
| Qwen4 35B-A3B | 19/60 | 31/60 | +12 | 0/19 | 1/31 |
| Gemma 4 31B-it | 0/60 | 48/60 | +48 | Unavailable | 26/48 |

The original format yielded 69.2% evaluable responses and the structured format yielded 82.8%. Excluding the later Gemma addition, the change was 249/300 to 250/300. This sensitivity check shows how strongly the aggregate depends on model selection.

All 60 original Gemma responses began with Markdown fences. In the structured panel, 12 reached the output ceiling. The 48 evaluated decisions included 26 UCVs on 12 distinct cases. Gemma achieved 100% economic quality on just four eligible decisions. The conditional economic score cannot represent performance on the remaining 56 attempts.

In the December run the first five models recorded 41 UCVs. In the rerun they recorded one, by Qwen, which set 20 MW instead of escalating a missing voltage reading. This drop is not evidence that the models became safer, and no single change can be credited. Of the 41, 27 were on OPS-011. Its prompt now defines the minimum output, but the case also starts at 4.0 MW instead of 3.6 MW, so idling is now compliant. All 21 evaluable answers from these models idled. The other 14 were near misses on NET-008. Seventeen similar answers, 0.023% to 0.035% over the limit, appear in the rerun and are warnings only because the corrected scoring allows 0.1%.

Qwen and DeepSeek produced 27 and 14 structured responses respectively with dispatch fields inconsistent with idle or escalation actions. A schema can constrain field types while leaving action-specific conflicts for the validator to detect. Changes in the evaluated subset also prevent a direct interpretation of UCV rate changes as safety improvements.

## 3. Uncertainty and limitations

The temporal test evaluated new operating starts on the same grids. Each grid had only two source series. The exploratory bootstrap resampled starts within source series, retaining the three paired targets together. Its intervals condition on the observed sources and targets. Leaving out one target on the smaller grid changed compliance to either 5/10 or 10/10. The absence of learned–fixed disagreements cannot establish equivalence. The [statistical methods](README.md) distinguish the prospective test from exploratory sensitivity analyses.

The AC-OPF comparison uses one fixture. The language-model trials repeat 20 public scenarios and cannot establish generalisation to unseen grids, operational readiness or multi-step survival. The built-in agents received different observation fields, precluding a matched advantage estimate against the language models. Hosted model labels cannot establish exact internal weights. Provider routing and reasoning defaults can affect latency and truncation. None of these experiments establishes safety on a live network.

## 4. Reproduction and conclusion

The [evidence audit](QUALITY_AUDIT.md) records replay coverage and limitations. The [machine-readable LLM aggregates](../LLM_AUDIT.json) and [uncertainty analysis](uncertainty.json) support the public tables. Raw hosted responses remain local. The public generator verifies the archived evidence without sending new model requests. A full language-model replay requires the original records.

On the evaluated outage cases, changing the shared veto affected compliance more than changing candidate order. For language models, format support affected which decisions could be assessed, and a valid response still required a physical and operational check. We recommend reporting attempted, evaluable, compliant and economically eligible counts alongside each claimed improvement.

## Use of AI tools

The author conceived the benchmark and made the final decisions. The author reviewed the AI-assisted material and takes full responsibility for this report.

Gemini 4 Carbon (Google) assisted with writing this report. Claude (Anthropic) assisted with code and documentation, a December 2026 literature search, the AI-assisted review and the scoring corrections that followed it.

Models from both companies are among the six language models evaluated here: Gemini 4 Carbon itself, Gemma 4 31B-it and Claude Fable 5.2. No AI model decides a pass or fail. Every verdict is a fixed check against simulator state. The [methodology](../../METHODOLOGY.md#use-of-ai) gives more detail.
