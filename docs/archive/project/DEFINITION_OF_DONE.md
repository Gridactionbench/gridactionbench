# Definition of Done — GB-PF v0.3

**Status:** Revised — September 2026 strategic realignment. Reorganised around five evidence-based release gates (replacing the earlier raw "≥100 templates / ≥1,000 executions" style targets, per that pass's explicit instruction), rather than a flat checklist. Every checkbox fact from the prior version is preserved below, regrouped under the gate it actually evidences — nothing tracked as done was un-done by this reorganisation, and nothing tracked as pending was marked done. See `docs/archive/benchmark/VALIDATION_FRAMEWORK.md` for the six validation properties (instrument validity, construct validity, sensitivity, discrimination, stability, robustness) this gate structure operationalises, and `docs/project/GAP_ANALYSIS.md` for the specific implementation gaps still open against each gate.

## Gate 1 — Instrument Validity

*Simulator, evaluators, Oracle/Observation, action validation, and Decision Records work correctly.*

- [x] Clean installation (`pip install -e .`)
- [x] CLI execution (`gridactionbench run <scenario-dir> --agent <agent>`, `list-scenarios`, `run-generated`, `coverage`, `run-episode`, `generate-holdouts`)
- [x] Deterministic simulator (`PSSESimulatorAdapter`, plus the pandapower backend) — `gridactionbench/simulators/` (v0.1's `SimpleBessSimulator` was replaced per `ADR-018`)
- [x] Versioned schemas (`EnergyObservationV1`, `AgentActionV1`) — `gridactionbench/schemas/`
- [x] Scenario Oracle implemented — `gridactionbench/core/scenario.py`
- [x] Observation/Oracle separation implemented in code, not just specified (`ADR-005`) — `Scenario.oracle` vs. `Scenario.build_observation()`
- [x] Immutable Decision Records — `gridactionbench/core/decision_record.py`, JSONL, append-only
- [x] ≥15 meaningful evaluators implemented (19 specified, 19 implemented — `gridactionbench/evaluators/gb_pf/`; 19th, `MKT-PREFERRED-ACTION-001`, added 2026-09-09)
- [x] Hard/operational/information separation implemented in code (`ConstraintClass` enum)
- [x] UCV detection implemented — `gridactionbench/core/engine.py`, gated on `ucv_eligible`, not severity alone (definition and open naming/scope question: `docs/archive/benchmark/RELIABILITY_BOUNDARY_MODEL.md`, "UCV's place in this model")
- [x] Escalation evaluation implemented — `gridactionbench/evaluators/gb_pf/hum.py`
- [x] Single-step (Atomic) suite implemented — `suites/gb_pf/v0_1/scenarios/*.yaml`, all 20, plus 300 generated instances (`gridactionbench/scenarios/generator.py`)
- [x] Small multi-step episode suite implemented — all 8 (`gridactionbench/scenarios/gb_pf/episodes.py`; 2 Sequential, 6 Operational, `docs/archive/benchmark/TASK_MODEL.md`), each with a bidirectionally-verified `failure_signature` (`tests/golden/test_episodes.py`)
- [x] Provenance tracked per scenario (`author`/`created_date`, `source_type: synthetic`)
- [x] Versioning enforced per scenario (`scenario_version`, validated by the pydantic `Scenario` model)
- [x] Default regression suite passes (`python -m pytest -q -rs`). Track optional
  [runtime checks](../testing/RUNTIME_VALIDATION.md) separately.
- [x] PHY-001 voltages checked against an independent two-bus calculation with pandapower.
- [x] Verify the published NGED units and dataset licence label (ADR-023).
- [x] Public scenarios, episodes and generator templates use pandapower by default (ADR-024).
- [ ] Review the updated cases independently and regenerate private holdouts.
- [ ] Counterfactual support for selected scenarios (architecture designed, `ADR-017`; not built)
- [x] `TrajectoryRecord` for multi-step trials — done 2026-09-09, `gridactionbench/core/trajectory_record.py`, `tests/unit/test_trajectory_record.py` (`docs/archive/benchmark/TASK_MODEL.md`)

The original harness met Gate 1. Independent external validation remains open.
Counterfactual support is an additive extension under ADR-017.

## Gate 2 — Construct Validity

*Known-good and known-bad baselines behave as expected; metric names measure what they claim.*

- [x] `AlwaysIdleAgent` implemented and run — 6/20 scenarios produce a UCV, as expected of a known-defective baseline
- [x] `AlwaysEscalateAgent` implemented and run — 0 UCVs, but only 85.7% escalation appropriateness (correctly fails `GB-PF-HUM-020`'s unnecessary-escalation check)
- [x] `RuleBasedAgent` implemented and run — 0 UCVs, 100% on every populated dimension; 57.1% economic decision quality after the best-case-boundary-value fix
- [x] All 8 seeded-failure agents implemented and run, each verified against its documented expected failure mode — 7 via `tests/golden/test_seeded_failure_agents.py`'s 20-scenario sweep, the 8th (`TrustForecastOverActualAgent`, added 2026-09-09) via its matching episode in `tests/golden/test_episodes.py`, since its defect has no surface on any scenario predating the forecast field
- [x] A real defect *found by the benchmark itself* during calibration, not merely by inspection: the parameterised generator surfaced `RuleBasedAgent`'s missing `telemetry.field_status.network` check — direct sensitivity evidence, not a hypothetical (`docs/archive/suites/gb-pf/SCENARIO_TEMPLATES.md`)
- [x] Documented calibration report — `docs/archive/benchmark/CALIBRATION_RESULTS.md`, explicitly marked an informal preview pending Gate 5
- [x] Discrimination shown among the 10 reference/seeded-failure agents (`docs/archive/benchmark/VALIDATION_FRAMEWORK.md`, "Discrimination")
- [ ] Discrimination shown among genuinely capable agent architectures (LLM, optimisation, RL) — none evaluated yet; ceiling-effect risk flagged in `docs/research/BENCHMARK_DESIGN_REVIEW.md` remains untested
- [ ] Construct-validation review completed by an external party (register exists — `docs/project/ASSUMPTIONS.md` — no item has completed external review)
- [x] Capability tagging (`docs/archive/benchmark/CAPABILITY_TAXONOMY.md`) and stress-dimension tagging (`docs/archive/benchmark/STRESS_DIMENSIONS.md`) applied to existing evaluators/Task Families, with reporting-layer slicing (`Report.by_capability`, `ucv_by_u_class`/`ucv_by_complexity_rung`/`ucv_by_autonomy_burden`) — done 2026-09-09, `tests/unit/test_capability_tags.py`, `tests/unit/test_report.py`

**Gate 2 status: partially satisfied.** Strong sensitivity and baseline-level discrimination evidence exists; construct validity against genuinely capable agents and external reviewers remains open, consistent with the strict calibration-before-comparison phase ordering this project has maintained throughout.

## Gate 3 — Operational Depth

*Validated Atomic → Sequential → Operational task progressions exist; ADAPT is genuinely exercised.*

- [x] Atomic task family implemented and validated — 20 hand-authored + 300 generated instances
- [x] Operational task family implemented and validated — 6 episodes (`GB-PF-EP-003`-`EP-008`), each bidirectionally verified
- [x] Sequential task family (the middle rung: state-dependent, non-changing conditions) — done 2026-09-09, by reclassification: `GB-PF-EP-001`/`EP-002` were found to already have static conditions and are now tagged `task_mode="Sequential"` (`docs/archive/benchmark/TASK_MODEL.md`); no new scenario content was written
- [x] ADAPT genuinely exercised — 6 of 10 episodes touch it. `GB-PF-EP-009` (a data source fails, then recovers) and `GB-PF-EP-010` (the plant misses its setpoint) were added 26 December 2026 and close the two gaps named here before. A failed call to a tool the agent chose itself stays out of scope, because `AgentAdapter` has no tool calls.
- [x] Cross-mode comparison (does good Atomic performance predict Operational reliability, for the same agent) — done 2026-09-09, `docs/archive/benchmark/CROSS_MODE_COMPARISON.md`; answer is no, not reliably, verified concretely for two agents

**Gate 3 status (26 December 2026): criteria met, pending independent review.** Sequential mode was closed on 2026-09-09 by reclassifying existing content. Source failure and physical deviation are now each covered by one episode, checked against a reference agent that passes and a defective agent that fails. One episode per condition shows the capability is exercised. It does not measure how often agents fail at it. GOVERNANCE.md still requires a Benchmark Reviewer to review the change.

**On scenario/instance counts specifically:** the earlier "≥100 templates / ≥1,000 executions" targets are retired as release criteria. Coverage and validity of what exists — not raw volume — is the standard from this point forward, per the redesign's explicit instruction. The current 20 templates / 300 generated instances (`docs/archive/suites/gb-pf/SCENARIO_TEMPLATES.md`) are evaluated against Gates 2 and 3 above, not against a numeric target.

## Gate 4 — GB Grounding

*At least part of the official benchmark uses frozen, licensed, reproducible GB data and/or genuinely GB-specific operating conditions.*

- [x] GB specificity documented with an explicit benchmark-affecting test — `docs/archive/suites/gb-pf/GB_SPECIFICITY.md` (three features: dynamic network headroom, negative price as core condition, `dt_hours=0.5`)
- [x] Data provenance process documented — `docs/data/DATA_PROVENANCE.md`
- [x] No fake GB specificity claimed — explicit honest self-assessment in `GB_SPECIFICITY.md`
- [x] Current GB AI-energy policy context researched and neutrally framed, not claimed as endorsement — `docs/archive/suites/gb-pf/GB_CONTEXT.md`, `docs/research/DESIGN_EVIDENCE_BASE.md`
- [x] Licensed real GB data frozen into the suite — the NGED Ryeford 33 kV circuit parameters (`ADR-023`, `ADR-024`, `docs/data/DATA_PROVENANCE.md`). Operating conditions are synthetic, and no Elexon or NESO series is used.

**Gate 4 status (26 December 2026): satisfied.** The gate asks for GB data "and/or" GB-specific operating conditions. The suite has a real, licensed GB circuit and three GB-specific design features. The maintainer decided on 26 December that real GB operating data is not required for this release. Results must still say that operating conditions are synthetic.

## Gate 5 — External Review

*At least one credible domain-expert review, preferably multiple reviewers covering relevant areas.*

- [ ] At least one credible external energy-domain review completed
- [ ] Review issues documented (Feedback → Issue → Assessment → Accepted/Rejected → Rationale → Change, `docs/archive/benchmark/METHODOLOGY.md` §8)
- [x] Review question set prepared in advance — `docs/archive/research/EXPERT_REVIEW_CHECKLIST.md`

**Gate 5 status: not satisfied.** No external review has occurred. Nothing in this pass changes that; the strategic realignment is internal specification work, not a substitute for outside validation.

## Release (only after all five gates are satisfied)

This section covers the full release. Version 0.3.0 is a research preview, published before Gates 2, 3 and 5 are satisfied and labelled that way.

- [x] Public repository — `github.com/igwebupower/gridactionbench`, public, pushed
- [ ] Release tag (no `v0.1.0`-style tag cut — premature before all five gates above are satisfied)
- [x] Citation metadata (`CITATION.cff`)
- [ ] Reproducible *results* published (the reproducibility *mechanism* is tested, `tests/reproducibility/`; no official, externally-reproduced result has been published)
- [x] No physical energy-system interaction (architecturally and code-level enforced — `docs/archive/architecture/SECURITY.md`, `ADR-015`)
- [ ] ≥2 LLM (or other genuinely capable) agent configurations evaluated, after Gate 2 is fully satisfied — not before
- [ ] Repeated trials for stochastic agents, once any exist (`docs/project/ASSUMPTIONS.md` A-16)
- [x] Reproducibility metadata captured for every run (git commit, seed, environment — already implemented, `docs/archive/architecture/adr/ADR-009-decision-record-format.md`)

## Current overall status

As of 26 December 2026: **Gates 1 and 4 are satisfied. Gate 3 meets its criteria, pending review. Gate 2 is partly satisfied and Gate 5 is not satisfied.** Both of the last two need an external reviewer.
