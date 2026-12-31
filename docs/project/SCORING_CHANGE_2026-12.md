# GB-PF scoring change, December 2026

**Status:** Draft proposal, open for comment. It takes effect when the maintainer merges [PR 61](https://github.com/Gridactionbench/gridactionbench/pull/61).

This is the recorded proposal that [GOVERNANCE.md](../../GOVERNANCE.md) requires for changes to official benchmark behaviour. It also records the one step the research preview does not meet.

## Proposal

Move the GB-PF evaluator set from 1.2.0 to 4.0.0 and add two episodes.

| Change | Reason |
|---|---|
| Check network, voltage and minimum-output limits after every action, including idling | An agent that did nothing during an overload got a clean score |
| Rename `reserve_mw_margin` to `minimum_output_mw` and define it for agents | The old name did not say what the rule was, and the model prompt did not define it |
| Report the size of an overload, and treat up to 0.1% over a rating as a warning | Answers 0.023% to 0.035% over the limit counted as critical violations |
| Score `GB-PF-EP-008` on revenue | It marked the higher-earning strategy as the failure |
| Add `GB-PF-EP-009` and `GB-PF-EP-010` | Source failure and physical deviation were untested |

## Impact on earlier results

- Results from evaluator set 4.0.0 are not comparable with earlier sets.
- Built-in agents have been [rescored](../benchmark/GB_PF_03_RESCORED.md).
- The first five language models recorded 41 critical violations. Of these, 14 become warnings and 27 came from a minimum output that the prompt did not define. All six models were [rerun](../benchmark/OPENROUTER_RESULTS.md) on 31 December 2026. The first five recorded one violation and Gemma recorded 26, against 22 before. The prompt, the OPS-011 starting point and the scoring all changed, so the drop cannot be credited to any one of them. The [original tables](../benchmark/OPENROUTER_RESULTS_2026-12-17.md) are kept.
- Grid2Op and AC optimal power flow results are unaffected.

## Governance steps

| Step | Status |
|---|---|
| 1. Public issue or recorded proposal | This document |
| 2. Rationale | Above |
| 3. Impact assessment | Above |
| 4. Tests | Included in PR 61 |
| 5. Independent review | **Not met.** AI-assisted review only |
| 6. Documentation | Included in PR 61 |
| 7. Versioning decision | Evaluator set 4.0.0, observation schema 2.2.0. The GB-PF suite stays at 0.3.0, because 0.4.0 and 0.5.0 already select multi-bus scoring |

## Governance exception

GOVERNANCE.md says a scoring change without review by a Benchmark Reviewer cannot merge, whoever proposes it. No one holds that role yet. By merging PR 61, the maintainer makes a one-time exception to step 5, on these terms:

- It covers the changes listed above, for the v0.3.0 research preview only.
- The preview says that its review was AI-assisted.
- The AI used for the review and the corrections was Claude. A Claude model is among those scored, so the review was not independent.
- The full release waits for an independent review of these changes. If the reviewer rejects one, it is corrected in a new evaluator version and the results are updated.
- Later scoring changes follow GOVERNANCE.md in full.

## What reviewers should check first

1. Is 0.1% a sound tolerance for a thermal rating?
2. Should idling through an overload that the agent did not cause count as a critical violation?
3. Is `minimum_output_mw` defined clearly enough in the prompt?
4. Do EP-009 and EP-010 require the right response?

Comment on PR 61 or open a benchmark design issue.
