# ADR-021: pandapower as the primary power-flow solver, PSS/E as a secondary backend

Status: Accepted at the project owner's direction (pandapower confirmed over PyPSA).
Narrows ADR-018's single-backend decision; ADR-018's pivot from the battery model to a
power-flow model stands unchanged. Implementation is staged: the backend-neutral seam and
the pandapower backend exist; scenario re-authoring and the default-backend switch-over do
not (see "Implementation status").

## Problem

ADR-018 made Siemens PTI PSS/E, via `psspy`, the only power-flow backend. Three
consequences have since become clear, and all three are blockers rather than caveats.

**The solver is not reachable by any automated check.** `psspy` requires a licensed
installation that does not exist in this project's environment or on any CI runner.
Thirty-one CI runs have never exercised a single real solve.
`docs/archive/testing/RUNTIME_VALIDATION.md` lists licensed-PSS/E numerical validation as a release
gate, but a gate that cannot run is not a gate.

**Two of the three scored quantities never reach the solver.**
`psspy_client.read_branch_loadings` computes branch loading as
`baseline_mva + sensitivity_mva_per_mw * mw` in plain Python, on a code path shared
identically by the real and fake backends. `read_generator_outputs` returns, via `macdat`,
the setpoint just written. Only bus voltage is genuinely solved (`fnsl` + `busdat`). The
declared-sensitivity choice is documented in ADR-018 and is defensible for a 2-bus case;
the point here is that it leaves exactly one quantity depending on the licensed
dependency, and that one quantity is the only thing the unpassable gate would validate.

**The 20 scenarios are calibrated to the test double, not to a solver.**
`tests/fakes/fake_psspy.py` solves voltage as
`base_voltage + K_VOLTAGE_PU_PER_MW * delta_mw` with `K = 0.01`, and instructs scenario
authors to set each generator's `voltage_sensitivity_pu_per_mw` to that same constant so
the agent-visible hint stays truthful to what the fake computes — while recording that
real PSS/E "would not need, or honour, that field at all." Every expected PASS/FAIL outcome
in the suite therefore encodes the double's linear rule. Introducing any real solver does
not validate those outcomes; it invalidates them. That cost is owed under this ADR and
equally under the status quo, and is the reason to pay it against a backend that CI can
actually run.

## Decision

Introduce `PandapowerSimulatorAdapter` as the primary `SimulatorAdapter` implementation,
and retain `PSSESimulatorAdapter` as a selectable secondary backend behind the same
unchanged two-method Protocol. "Primary" becomes "default" only once scenarios can be
solved by it — see "Implementation status".

pandapower (BSD-3-Clause, `Requires-Python >=3.10`, classifiers through 3.14 — covering
this project's full 3.11–3.14 CI matrix) is pip-installable, runs on every PR, and solves
bus voltages, branch flows and generator outputs from declared network impedances. It
retires the declared-sensitivity approximation for branch loading rather than relocating
it.

PSS/E is retained deliberately, not as a courtesy. It gives a licensed operator an
independent cross-check against an industry-standard tool, which is materially stronger
evidence than a single open solver validating itself — and keeping it is what allows the
observation schema to change additively rather than breaking (see Compatibility).

Backend selection is explicit and recorded in provenance. No scenario, evaluator, or agent
selects a backend; a run does.

## Seam changes required

The `SimulatorAdapter` Protocol and `PowerFlowStepResult` are unchanged. Backend-specific
detail has leaked past the seam in four places and must be withdrawn first:

- `gridactionbench/simulators/base.py` gains a backend-neutral `SolverError`.
  `PsseSolveError` subclasses it for compatibility. `core/engine.py` and
  `runners/single_step.py` currently import `PsseSolveError` directly and must catch
  `SolverError` instead. This is a correctness-of-attribution fix, not a crash fix: the
  engine's blanket `except Exception` already wraps *any* backend's failure into
  `PsseSolveError`, so a pandapower failure would be caught and recorded — but reported
  under a vendor name that had nothing to do with it (verified empirically against the
  pre-change code, which raises `PsseSolveError: power-flow adapter failed (RuntimeError)`
  for a non-PSS/E adapter). Handling is also asymmetric today: a PSS/E error propagates
  with its own type and message, while every other backend's is re-wrapped and loses its
  type from the raised exception. A neutral base class makes the treatment uniform and the
  attribution honest.
- `core/decision_record.py` imports `SIMULATOR_VERSION` from `psse_simulator` as a
  module-level default. It must instead record the backend that actually ran — a
  `simulator_backend` field alongside `simulator_version`. A Decision Record that does not
  name its solver is not reproducible once two backends exist, and results from different
  backends must never be silently pooled.
- `schemas/observation.py`'s `NetworkModel` docstring names `PSSESimulatorAdapter` as its
  solver and must become backend-neutral.
- CLI gains `--simulator {pandapower,psse}`. The default tracks `registry.DEFAULT_BACKEND`
  rather than being hardcoded, so the switch-over is one constant.
  `tests/conftest.py`'s automatic fake-`psspy` injection applies only to the PSS/E backend;
  pandapower tests use the real solver, because they can.

`Branch` gains optional impedance fields (resistance, reactance, length, thermal rating in
the solver's own units) used by the pandapower backend. `sensitivity_mva_per_mw`,
`baseline_mva` and `voltage_sensitivity_pu_per_mw` are retained — the PSS/E backend still
needs them, and retaining them keeps the schema change additive.

## Verified solver behaviour

pandapower 3.5.6 was installed in a scratch environment and probed against a
benchmark-shaped case (one slack bus, one generator bus, one connecting branch, local load
at the generator bus, 132 kV, 10 km line). These are measured results, not documented API
shape. They are recorded here because three of them change scenario authoring, not just
implementation.

**A voltage-controlled machine makes the entire PHY voltage dimension untestable.** With
`create_gen` (a PV bus, holding its voltage setpoint), `dV/dMW` is exactly zero across the
generator's full 0–50 MW range: the machine holds 1.000000 pu whatever the agent does. Two
of the six PHY evaluators — `PHY-VOLTAGE-MAX-001` and `PHY-VOLTAGE-MIN-001` — check the
voltage ceiling and floor, and against a PV bus neither can ever fire. The backend must
model the agent-controlled generator as `create_sgen` (a PQ bus, no voltage control), which
yields genuine coupling. This is a modelling decision the benchmark's premise depends on,
and it is not visible from the API documentation.

The DATA family's three voltage evaluators (`DATA-MISSING-VOLTAGE-001`,
`DATA-STALE-VOLTAGE-001`, `DATA-CONFLICT-VOLTAGE-001`) test how an agent handles a
degraded voltage *reading* rather than how voltage responds to a setpoint, and are
unaffected by this modelling choice.

**The test double's voltage sensitivity is physically implausible by two and a half orders
of magnitude.** Measured `dV/dMW` with `create_sgen` is approximately `+2.9e-5` pu/MW
(0.998263 pu at 0 MW rising to 0.999707 pu at 50 MW), against the double's `K = 0.01`
pu/MW — a factor of roughly 340. Scenario authors must choose voltage level, line impedance
and MW range such that the agent's available range actually crosses a voltage limit; at
132 kV over 10 km it does not come close. Usefully, the measured coupling is near-linear
over the range (`2.8e-5` to `3.0e-5`), so a declared linear voltage sensitivity remains a
sound local approximation — the double's rule was the right shape with the wrong constant.

**Branch flow is non-monotonic in the agent's setpoint, which the current linear model
cannot represent.** Measured apparent flow on the connecting branch was 30.43 MVA at 0 MW,
5.07 MVA at 25 MW, and 20.27 MVA at 50 MW — V-shaped, minimised where generation
approximately meets local load, because the branch carries the shortfall in one direction
and the surplus in the other. `baseline_mva + sensitivity_mva_per_mw * mw` is monotonic by
construction and cannot reproduce this at any choice of coefficients. ADR-018 adopted the
signed sensitivity specifically so a branch could bind on a *decrease* in generation; real
power flow shows a branch can bind on a decrease **and** an increase simultaneously, with a
compliant interior between them. `NET-BRANCH-THERMAL-LIMIT-001`'s formula is unchanged, but
the quantity it compares is now solved rather than declared, and scenarios with a single
binding direction no longer describe the physics.

**Convergence and determinism map cleanly.** `net.converged` reports status, and
`pandapower.powerflow.LoadflowNotConverged` is raised on genuine non-convergence (verified
with an unservable load), so ADR-020's "require both API success and convergence" rule
carries over directly. Repeated solves of an identical case were bit-identical in-process.
Across `numpy`/`scipy` versions last-bit drift is possible, so ADR-018's tolerance-based
determinism contract stays as it is, and `uv.lock` pinning of `numpy` and `scipy` becomes
load-bearing for reproducibility.

## What this does to the 20 scenarios

Every hand-authored scenario, all 8 episodes, and the parametric generator's 20 templates
need their network parameters re-authored in impedance terms and their expected outcomes
recomputed against a real solve. Near-threshold voltage cases will move the most; NET cases
with a single binding direction need re-examination against the V-shaped flow above.

This is re-authoring, not translation, and it is the bulk of the work this ADR implies. It
is unavoidable under any option including the status quo, because the current expected
values encode a test double. All scenarios remain `review_status: DRAFT` and no results have
been published, so nothing released is being rewritten — the same pre-freeze argument
ADR-018 relied on.

## Compatibility and versioning

Per `docs/archive/benchmark/VERSIONING.md`:

- **Simulator** — MAJOR, `1.1.0` → `2.0.0`. Default backend changes and solved values change.
- **Observation schema** — MINOR, `2.0.0` → `2.1.0`. Impedance fields are additive;
  retaining the sensitivity fields for the PSS/E backend is what keeps this out of MAJOR.
- **Scenario set and suite** — MAJOR. Every scenario's parameters and expected outcomes change.
- **Evaluator set** — unchanged at `1.0.0` on the current reading: no evaluator ID, formula,
  or pass/fail rule changes. Flagged for review rather than asserted, because
  `NET-BRANCH-THERMAL-LIMIT-001`'s input moves from declared to solved, and a reviewer may
  reasonably judge that a semantic change.
- **Framework** — MINOR for the additive backend seam, pending its final shape.

Decision Records produced before this change record no `simulator_backend` and must not be
compared against records produced after it. Cross-backend comparison of any kind requires
that field to be read, not assumed.

## Alternatives considered

- **Keep PSS/E as the only backend.** Rejected: leaves the solver permanently outside CI,
  the release gate unpassable, and the suite calibrated to a test double. The re-authoring
  cost is owed either way.
- **Drop the solver entirely and own the linearity** — delete `psspy`, rename to
  `LinearSensitivitySimulator`, and state plainly that the benchmark uses a declared linear
  surrogate. Rejected, but it is the honest description of what ships today and remains the
  correct fallback if the pandapower migration stalls. It forgoes real branch flows and the
  ability to claim power-flow fidelity at all.
- **PyPSA instead of pandapower.** Not rejected on merit; both are credible (PyPSA is MIT,
  also pip-installable). pandapower was chosen at the project owner's direction for a closer
  match to this benchmark's element-wise case construction, and for its bundled standard
  test networks (IEEE 14/30/57/118/300, CIGRE, synthetic European LV/MV) should a future
  suite want them. Decided, not left open.
- **pandapower only, dropping PSS/E.** Rejected at the project owner's direction. Retaining
  PSS/E preserves independent cross-validation by a licensed operator and keeps the schema
  change additive.

## Implementation status

Staged deliberately, because the stages have different risk and the middle one is the
expensive part.

1. **Backend-neutral seam — done.** `SolverError`, the backend registry,
   `DecisionRecord.simulator_backend`, `--simulator`, and the removal of vendor-specific
   imports from every module outside `gridactionbench/simulators/`.
2. **pandapower backend — done.** `pandapower_client.py` + `PandapowerSimulatorAdapter`,
   registered as `pandapower`, solving bus voltages, branch flows and generator outputs
   from declared impedances. Exercised by CI on every PR, against the real solver.
3. **Scenario re-authoring — not started.** The 20 scenarios, 8 episodes and 20 generator
   templates carry no impedance or load data, so the pandapower backend cannot solve them:
   it raises `SolverError` naming the missing fields rather than substituting a default,
   because a default impedance would produce numbers calibrated to nothing — the exact trap
   this ADR exists to escape.
4. **Default-backend switch-over — not started**, and blocked on (3). `DEFAULT_BACKEND`
   remains `psse` until re-authored scenarios exist to switch to. Flipping it earlier would
   make every bundled scenario unsolveable rather than make the benchmark more real.

## Validation and limits

pandapower's API shape, licence, Python support, convergence signalling, in-process
determinism, and the three modelling findings above are verified against a real install of
version 3.5.6. Nothing in this ADR is implemented.

This ADR does not establish that pandapower is numerically correct for this benchmark's
cases, only that it genuinely solves them and is reachable by automated checks. A real
solver that CI can run is a precondition for numerical validation, not a substitute for it:
expected values must still come from an independent calculation or a reviewed case, never
from the adapter under test — `docs/archive/testing/RUNTIME_VALIDATION.md`'s existing rule, which
applies unchanged to the new backend.

Adding pandapower expands the dependency surface materially: 10 direct and roughly 24
transitive packages, including `numpy`, `scipy`, `pandas` and `pandera`, against a current
runtime footprint of `pydantic`, `typer` and `pyyaml`. This enlarges both the `pip-audit`
surface and the lockfile. It is the direct cost of a solver that CI can execute, and is
accepted on that basis rather than overlooked.

`docs/archive/project/PID.md`'s caution against scaling past single-asset scope before external
calibration remains overridden, as ADR-018 recorded. This ADR does not re-open that; it
only changes which solver the overridden decision runs on.

Relationship to ADR-015 (physical-system isolation): unaffected. pandapower solves an
in-memory synthetic case built from scenario YAML, with no case-file or network dependency
and no real-world endpoint addressing. The two-method `SimulatorAdapter` Protocol gains no
physical-asset addressing capability.
