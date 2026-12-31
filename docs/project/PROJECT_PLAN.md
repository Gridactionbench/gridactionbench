# Project Plan

**Status:** Updated 31 December 2026. The phase table covers work up to and including PR #50, which merged the paired Grid2Op validation and the six-model LLM report. Release gates and next steps include the changes since. It is the project's tracking document. Dates come from the commit history. The detailed backlog and PID from September are in [the archive](../archive/project/), and their status lines have not been updated since September 2026. Where they disagree with this plan, this plan is current.

## Phase summary

The original windows were indicative, set in the master brief of September 2026. After Phase 3, the work moved to a different power-system model, which pushed most later phases from October into November and December.

| Phase | Original window | Actual | Status |
|---|---|---|---|
| 0 — Foundation | 9–11 Sep | 8–11 Sep | **Complete.** Specification, research, governance and community files. |
| 1 — Technical spike | 12–18 Sep | 8 Sep | **Complete.** End-to-end pipeline, CLI, 20 scenarios. Gate 1 passed. |
| 2 — Evaluation core | 19–27 Sep | 8–9 Sep | **Complete.** All 18 evaluators across the seven families were already delivered in Phase 1. On 9 Sep they were tagged by capability and stress dimension, and a dedicated MKT evaluator was added. |
| 3 — Scenario engine | 22–30 Sep | 8–9 Sep | **Complete.** Parameterised generator with 20 templates, Sequential task mode, TrajectoryRecord schema, episodes EP-007 and EP-008. The remaining gap, ADAPT depth, was closed on 26 December with episodes EP-009 (source failure) and EP-010 (plant misses its setpoint). |
| 4 — Benchmark calibration | after Phase 3 | 9 Sep; redone 13 Dec | **Complete.** Reference and seeded-failure agents were calibrated on the battery model in September. Once the power-flow model replaced it, all 15 built-in agents were re-run (1,050 decisions, [GB-PF 0.3 baselines](../benchmark/GB_PF_03_BASELINES.md)). |
| 5 — GB data | 1–7 Oct | 3–13 Dec | **Partly complete.** Network parameters now come from a real NGED 33 kV circuit (ADR-023, ADR-024). Operating conditions remain synthetic, and no Elexon or NESO time series is used. |
| 6 — Resilience and adversarial testing | 5–11 Oct | 14–16 Dec | **Partly complete.** Outage resilience was covered by single-line outage sweeps over all 59 and 186 branches of the 36- and 118-substation Grid2Op networks. A diversified GB-PF candidate edition varies adversarial messages and telemetry faults. The public GB-PF suite still has only 4 DATA cases and 1 ADV case, and has not grown. |
| 7 — External validation | 8–16 Oct | — | **Not started.** A reviewer checklist exists, but no domain expert has reviewed the benchmark. This now blocks the remaining phases. |
| 8 — LLM and agent comparison | after Phases 4 and 7 | 14–31 Dec | **Complete, out of order.** Claude ran a 60-response pilot on 14 Dec. A six-model comparison followed on 17 Dec: 720 attempts in two response formats, 562 of them evaluable. All six were rerun on 31 Dec under the corrected scoring, with 547 of 720 evaluable. The plan required Phase 7 feedback first. No documented decision relaxing that rule exists (see Change control). |
| 9 — Benchmark freeze | 16–19 Oct | 16 Dec | **Complete for the v1 research protocol.** Metrics M1–M7 were defined and the Grid2Op splits frozen, and the test protocol was locked at commit `55ad2cc`. No package release was cut. The package stays at 0.2.0. |
| 10 — Official experiment | 19–23 Oct | 16–17 Dec | **Complete.** The final temporal test ran all nine reserved Grid2Op starts and published paired uncertainty analysis. Those windows are now spent. |
| 11 — Public release | 23–27 Oct | 18 Dec | **Partly complete.** The repository is public under the Gridactionbench organisation, contribution and security guidance went in with PR #51, and `master` is protected. Still missing: a tagged release, a citable archive (for example Zenodo) and the documentation trim on this branch. |
| 12 — DESNZ evidence | 24 Oct–5 Nov | — | **Not started.** No evidence report has been drafted. |

### Work added outside the original phases

| When | Work |
|---|---|
| 5–7 Nov | Replaced the battery storage model with PSS®E power flow (ADR-018). Added a hardened agent sandbox (ADR-019, ADR-020). |
| 30 Nov–13 Dec | Added pandapower as a licence-free solver behind a backend-neutral interface, then made it the default (ADR-021, ADR-024). Renamed the suite from GB-BESS to GB-PF (ADR-022). Added repeated trials (`--trials`). |
| 14–15 Dec | Built seed-free GB-PF holdout candidate banks and a private multi-bus candidate. Compared GridSFM and GraphKit GENCO against conventional AC-OPF. |
| 16 Dec | Grid2Op programme: case-14 stress pilot, 36- and 118-substation controller comparisons, ICAPS transfer, N-1 sweeps, DDDQN audit, overload veto and Ranker6 scaling. |

## Release gates

These gates were defined in the September realignment and are listed in the archived [Definition of Done](../archive/project/DEFINITION_OF_DONE.md). Gates 3 and 4 were updated there on 26 December.

| Gate | Status now |
|---|---|
| 1 — Instrument validity | Satisfied |
| 2 — Construct validity | Partly satisfied. Baseline discrimination and frontier-model runs exist. External construct review does not. |
| 3 — Operational depth | Criteria met, pending review. EP-009 and EP-010 add source failure and physical deviation. |
| 4 — GB grounding | Satisfied. The network data is real NGED circuit data. The maintainer decided on 26 December that real operating data is not required for this release. Operating conditions stay labelled synthetic. |
| 5 — External review | Not satisfied. The December 2026 review was AI-assisted and does not count towards this gate. |

## Next steps

1. **External domain review (Phase 7, Gate 5).** Recruit at least one power-systems reviewer and use the [expert review checklist](../archive/research/EXPERT_REVIEW_CHECKLIST.md). This is the main blocker for any stronger claim.
2. **Record the Phase 8 ordering decision.** Write down why the LLM comparison ran before external review, and update the risk register to match.
3. **Regenerate private holdouts.** The private bank holds only holdouts from the battery-model era, and they no longer validate. With pandapower as the default solver, holdouts can now be regenerated without a PSS®E licence.
4. **Review the ADAPT episodes (Gate 3).** EP-009, EP-010 and the evaluator set 4.0.0 scoring change need an independent reviewer. They enter the preview under a recorded [exception](SCORING_CHANGE_2026-12.md#governance-exception).
5. **Release (Phase 11).** Publish v0.3.0 as a research preview on 11 January 2027, labelled as AI-assisted, and mint a citable archive. The full release follows step 1 and needs all five gates.
6. **DESNZ evidence report (Phase 12).** Draft it from the [results](../RESULTS.md), keeping the same limits on claims.

## Critical path dependencies

- Phase 9 originally depended on Phases 5, 6 and initial Phase 7 feedback. The v1 protocol was frozen without Phase 7. Any freeze for a public leaderboard or an official release should still wait for external review.
- Phase 12 depends on Phase 7. An evidence report without outside review should be labelled as internal findings.

## Change control

A change to phase ordering or scope requires updating this document and the risk register together. The risk register is kept locally and is not published. Phase 8 ran before Phase 7, which breaks the original ordering rule. This update records that departure, but the rationale and the risk-register entry are still outstanding (next step 2).
