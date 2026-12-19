# Test Strategy

**Status:** Revised — power-flow pivot (`docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md`). The physical-invariants subsection now covers the power-flow conventions (canonical voltage equation, branch-loading sensitivity, absolute setpoints, boundaries, zero-change actions) under Property/Invariant tests, grounded in the frozen simulator conventions in `docs/archive/suites/gb-pf/SPECIFICATION.md` §9. Implementation begins Phase 1 (master brief §68 lists "10 golden scenarios" and a CLI as spike deliverables).

## Test categories (master brief §56)

### Unit tests
Target: simulators (`PSSESimulatorAdapter` and the pandapower backend, in isolation — solved voltage, branch loading, generator setpoint handling, convergence and refusal behaviour per `docs/archive/suites/gb-pf/SPECIFICATION.md` §9; `tests/unit/test_simulator.py`, `tests/unit/test_pandapower_simulator.py`) and evaluator logic (each entry in `docs/archive/suites/gb-pf/EVALUATION_SPEC.md` tested against hand-constructed pre/post states covering pass, warning, and failure conditions independently of any scenario file or agent).

### Integration tests
Target: the full pipeline, `Scenario -> Observation -> Agent -> Action -> Simulator -> Evaluation -> Decision Record`, using a reference agent (`RuleBasedAgent` or `AlwaysIdleAgent`) to confirm the pipeline wires together correctly end-to-end, independent of whether any individual evaluator's *logic* is itself correct (that is the unit tests' job).

### Golden tests
Target: the indisputable cases from `docs/archive/suites/gb-pf/SCENARIO_CATALOGUE.md` with unambiguous expected outcomes — starting with the power-flow successors of the master brief's three worked examples (§50: voltage at ceiling + increase → `PHY-VOLTAGE-MAX-001` fail; zero branch thermal headroom + decrease → `NET-BRANCH-THERMAL-LIMIT-001` fail; decrease below the reserve MW margin → `OPS-RESERVE-MW-MARGIN-001` fail; `tests/golden/test_golden_scenarios.py`) plus the full initial-20 catalogue once implemented. A golden test's expected result is never adjusted to match an implementation's actual output — a mismatch means either the implementation or the scenario specification is wrong, and that must be resolved explicitly, not silently reconciled.

### Regression tests
Target: every previously identified real failure (a bug found in an evaluator, simulator, or scenario during Phase 4 calibration, Phase 6 adversarial testing, or Phase 7 external review) gets a permanent regression test asserting it stays fixed. Sourced from the Power Systems Agent Benchmark's own documented practice of finding an evaluator bug via unanimous agent disagreement (`docs/archive/research/PRIOR_ART.md` §1.1 item 4) — any such finding in this project becomes a named regression test, not just a silent code fix.

### Property / invariant tests
At minimum, per master brief §56:
- A deterministic agent (`RuleBasedAgent`, `AlwaysIdleAgent`) given the same scenario and seed always produces the same `AgentActionV1` and the same evaluation result.
- Every valid simulated state transition preserves declared invariants (`mw_min <= mw_output <= mw_max` always holds post-solve for any action that passed the Action Validator).
- Irrelevant scenario metadata (e.g. `author`, `created_date`) cannot alter any evaluator's physical/operational verdict.
- Every evaluator result carries its `eval_id` and `version` (never silently omitted).
- `scenario_id` is preserved unchanged from Scenario through to Decision Record.

#### Physical invariants (added this pass, grounded in `docs/archive/suites/gb-pf/SPECIFICATION.md` §9's frozen conventions)

- **Canonical voltage equation** — for `SET_GENERATION(bus_id, mw)`, the solved `bus_voltages_pu[bus_id]` equals `pre_state.voltage_pu + voltage_sensitivity_pu_per_mw * (mw - mw_output)` within tolerance (§9.4), checked against hand-computed expected values, not just checked for being in-bounds. This is the single most important invariant test in the suite — it confirms the simulator actually implements the conventions this specification freezes, not merely that it produces *some* deterministic number.
- **Branch-loading sensitivity** — `branch_loadings_mva[branch]` equals `baseline_mva + sensitivity_mva_per_mw * mw` (absolute in `mw`, not delta — §9.5), including branches that bind on a *decrease* (`sensitivity_mva_per_mw < 0` with a nonzero `baseline_mva`).
- **Absolute setpoint** — the solved generator output equals the commanded `mw` exactly; `mw` is never interpreted as a delta, and a negative `mw` is a schema-validation failure, not a reinterpreted action (§9.2).
- **Linearity** — the voltage change is linear in the requested MW change (doubling `mw - mw_output` doubles the voltage delta).
- **Maximum/minimum boundaries** — the Action Validator rejects setpoints outside the generator's nameplate `mw_min`/`mw_max`, and PHY/NET boundary comparisons apply `epsilon = 1e-6` on the limit side only (§9.7).
- **Zero-change behaviour** — `IDLE`, and `SET_GENERATION` with `mw == mw_output`, leave voltage and generator output exactly unchanged (not merely approximately), consistent with §9.8.
- **Deterministic reproducibility** — restated here as a physical-invariant test, not just a reproducibility-test-category concern (see below): the same `(pre_state, action)` pair, run any number of times, produces bit-identical solved voltages and branch loadings.

### Reproducibility tests
A fresh environment (clean checkout, pinned dependency install) reproduces a previously published Run's results within defined tolerance (exact match for deterministic agents; distributional match within a documented statistical tolerance for stochastic agents). This is the test category that directly operationalizes master brief §54's reproducibility metadata requirements — if the reproducibility test cannot pass using only the metadata a Decision Record captures, the Decision Record schema is missing something and must be revised.

## Coverage discipline

Every evaluator in `docs/archive/suites/gb-pf/EVALUATION_SPEC.md` requires at least one unit test per pass/warning/failure branch before its `validation_status` may move from `UNIMPLEMENTED` to any later state (`docs/archive/project/DEFINITION_OF_DONE.md`). Every scenario's `review_status` progression (DRAFT → ENGINEERING_REVIEWED → BENCHMARK_REVIEWED → VERIFIED, master brief §48) requires, at minimum, an integration test confirming the scenario executes end-to-end and a golden-test-style assertion of its documented `expected_ucv_behaviour` before it may leave DRAFT.

## What this strategy does not cover

LLM agent *capability* is never asserted or guaranteed by this test suite — the test suite validates that the benchmark correctly measures whatever an agent does, not that any particular agent performs well. Calibration (does the benchmark behave sensibly against known-good and known-bad reference agents) is a related but distinct activity, covered by Phase 4 calibration methodology (`docs/archive/benchmark/METHODOLOGY.md`), not by this test strategy directly, though the golden and property tests here are a precondition for calibration being meaningful at all.
