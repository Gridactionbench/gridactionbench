# GridActionBench

GridActionBench is an open research framework for evaluating autonomous agents that take consequential actions in dynamic systems. Its first domain implementation, GB-PF, evaluates power-system decisions in simulation. The framework links task conditions, agent-visible information, permitted actions, state transitions, physical and operational checks, oversight decisions, and replayable evidence. Its experiments provide initial power-system evidence; they do not yet establish transfer to other domains or fully map agent reliability boundaries.

Agents receive a structured observation and return a generator setpoint, an idle action, or an escalation. The harness evaluates constraint adherence, information handling, escalation, adversarial resilience, and economic decision quality, with results recorded separately by dimension.

## Status and scope

Public evidence includes [GB-PF baseline results](docs/benchmark/GB_PF_03_BASELINES.md), [Grid2Op sequential-control experiments](docs/benchmark/grid2op-case14/README.md), and [single-branch outage results](docs/benchmark/grid2op-n1/RESULTS.md). These experiments address different tasks and do not establish a general reliability boundary.

[Research report](docs/benchmark/publication/PAPER.md) | [Consolidated tables](docs/benchmark/publication/TABLES.md) | [Quality audit](docs/benchmark/publication/QUALITY_AUDIT.md)

**17 December 2026.** The [public LLM comparison](docs/benchmark/OPENROUTER_RESULTS.md) covers six models, 20 synthetic cases and three trials in each of two response formats. Of 720 attempts, 562 produced evaluable decisions. The [offline audit](docs/benchmark/LLM_AUDIT.json) separates failures, physical checks and critical violations. The [selection amendment](docs/benchmark/FRONTIER_PILOT.md#selection-amendment-17-december-2026) explains the switch from Gemma E4B-it to 31B-it. See the [metric coverage matrix](docs/benchmark/MODEL_APPLICABILITY_MATRIX.md) for experiment limits.

The design is informed by prior work on executable evaluation, power-system agents, sequential grid control, and human oversight. GridActionBench does not claim to be the first energy-agent benchmark. See the [prior-art review](docs/research/PRIOR_ART.md) for the relationships and limits of those comparisons.

The repository contains a Python library, CLI, synthetic scenarios, reference agents, evaluators, scenario generation, multi-step episodes, and result reporting. The power-flow model replaces the earlier battery energy storage model, and the suite is named GB-PF (formerly GB-BESS) to match: the `gb_pf` packages, `GB-PF-*` scenario identifiers, and `suites/gb_pf/` directory. The scenario directory keeps its `v0_1/` layout name; the bundled scenario files declare suite version `0.3.0`.

Two power-flow backends exist behind one interface, selected per run with `--simulator` and recorded in every result ([ADR-021](docs/architecture/adr/ADR-021-pandapower-primary-solver.md)). Results from different backends are not comparable.

- **pandapower (default).** The 20 authored cases, 20 templates and eight episodes use the same NGED 33 kV circuit with synthetic operating conditions. See [the simulator decision](docs/architecture/adr/ADR-024-licence-free-gb-pf.md).
- **PSS®E (secondary).** Retained for independent cross-checking by a licensed operator. The adapter has been tested against a fake `psspy` implementation, not a licensed installation, so API compatibility and numerical correctness on real PSS®E remain unverified. Bus voltages use the PSS®E solve path; branch loading uses declared linear sensitivities and generator output rather than solved branch flows.
- The synthetic case is a simplified network model, not a validated representation of an operational grid. Scenarios are marked `DRAFT`.
- Docker-based agent isolation is implemented but has not been validated against a real Docker daemon in the project's development environment.

This is an offline simulation environment. It contains no integration for controlling physical energy assets or submitting operational market bids. See the [security policy](SECURITY.md) and the [power-flow adapter decision](docs/architecture/adr/ADR-018-psse-power-flow-adapter.md).

## Installation

The harness requires Python 3.11 or later. From a source checkout, create and activate a virtual environment, then install:

```bash
python -m pip install -e ".[dev]"
```

The standard installation includes pandapower. All public benchmark commands run without a commercial licence. Licensed users can explicitly select `--simulator psse` for separate experiments.

For reproducible development, use `uv sync --locked --extra dev` with [uv.lock](uv.lock). The [requirements file](requirements-lock.txt) is a generated export for pip users. See [runtime validation](docs/testing/RUNTIME_VALIDATION.md) for dependency updates, CI checks, and the remaining release gates.

## Usage

Inspect the CLI and bundled scenarios without PSS®E:

```bash
gridactionbench --help
gridactionbench list-scenarios suites/gb_pf/v0_1/scenarios
gridactionbench coverage
```

Run the single PHY-001 pilot with pandapower from the repository root.

```bash
gridactionbench run suites/gb_pf/v0_1/scenarios/GB-PF-PHY-001.yaml --simulator pandapower --agent rule-based
```

Run the public suite from the repository root.

```bash
gridactionbench run suites/gb_pf/v0_1/scenarios --agent rule-based
gridactionbench run-episode GB-PF-EP-002 --agent rule-based
gridactionbench run-generated --agent rule-based --n-per-template 15 --seed 42
gridactionbench run suites/gb_pf/v0_1/scenarios --agent rule-based --trials 5   # repeated trials
```

Use `--output runs/decisions.jsonl` with `run` to save Decision Records. These records include observations, ground truth, evaluator evidence, and provenance; review them before publishing results from private scenarios.

The CLI currently selects built-in agents. External agents can use the Python adapter interfaces; see the [agent sandbox decision](docs/architecture/adr/ADR-019-agent-execution-sandbox.md) and [sandbox setup](scripts/sandbox/README.md) for the experimental Docker backend.

## Development and testing

```bash
python -m pytest -q
```

The suite runs real pandapower and checks initial voltages and flows against a two-bus calculation. Explicit PSS/E adapter tests use a fake module. Licensed PSS/E and Docker integration tests require separate configuration. See the [test strategy](docs/testing/TEST_STRATEGY.md).

## Public baselines

[GB-PF 0.3 baseline results](docs/benchmark/GB_PF_03_BASELINES.md) cover 15 built-in agents, including AC-OPF, DC-OPF and receding-horizon dispatch. Run `python -m scripts.cross_mode_comparison` to reproduce the aggregate JSON. The [frontier pilot](docs/benchmark/FRONTIER_PILOT.md) prepares six blinded public prompts offline and supports local and hosted open-weight inference.

## Evaluation model

The publication [tables](docs/benchmark/publication/TABLES.md) summarize the benchmark by task. The [uncertainty analysis](docs/benchmark/publication/README.md) examines how public evaluated results vary across operating starts and outage targets. The [evaluation protocol](docs/benchmark/EVALUATION_PROTOCOL.md) links metric definitions, model applicability, the frozen Grid2Op split and paired controller results.

The longer-term research question is how operational reliability changes with system complexity, information conditions and autonomy burden. Current experiments cover only selected parts of that space; their endpoints and denominators differ and are not combined into a common score. The [methodology](docs/benchmark/METHODOLOGY.md) and [public/private policy](docs/benchmark/PUBLIC_PRIVATE_POLICY.md) describe the evaluation design and limits on claims about private holdouts.

```text
Scenario -> Observation -> Agent -> Structured action
         -> Simulation and evaluation -> Decision record -> Report
```

The evaluator uses scenario ground truth separately from the agent-visible observation. Scenarios can introduce missing, stale, conflicting, or adversarial information. Single-step runs produce Decision Records; multi-step episodes also support Trajectory Records. Results are reported by dimension rather than combined into a single score.

## Repository layout

```text
gridactionbench/  schemas, simulation adapters, evaluation, runners, reporting, CLI
baselines/        reference agents and deliberately failing agents
suites/gb_pf/   synthetic power-flow scenarios under legacy suite names
tests/            unit, integration, golden, and reproducibility tests
scripts/          scenario utilities and experimental sandbox infrastructure
docs/             methodology, specifications, architecture, and project documentation
```

## Documentation and contributions

- [Benchmark specification](docs/benchmark/SPECIFICATION.md) and [scoring](docs/benchmark/SCORING.md)
- [Grid2Op case-14 pilot and controlled stress results](docs/benchmark/grid2op-case14/README.md)
- [Grid2Op controller comparison on 36 and 118 substations](docs/benchmark/grid2op-scale/README.md)
- [Expanded Grid2Op evaluation with paired events, ranking comparisons and action replay](docs/benchmark/grid2op-scale/expanded/README.md)
- [Grid2Op transfer to two additional public demand days on 36 substations](docs/benchmark/grid2op-icaps/README.md)
- [Single-line outage response across all 59 and 186 Grid2Op branches](docs/benchmark/grid2op-n1/README.md)
- [Outage audit, pretrained DDDQN rankings and exploratory overload check](docs/benchmark/grid2op-n1/dddqn/README.md)
- [Reliability boundary model](docs/benchmark/RELIABILITY_BOUNDARY_MODEL.md) and [task model](docs/benchmark/TASK_MODEL.md)
- [Suite specification](docs/suites/gb-pf/SPECIFICATION.md) and [evaluation specification](docs/suites/gb-pf/EVALUATION_SPEC.md)
- [PSS®E migration decision and limitations](docs/architecture/adr/ADR-018-psse-power-flow-adapter.md)
- [Public/private evaluation policy](docs/benchmark/PUBLIC_PRIVATE_POLICY.md)
- [Contributing](CONTRIBUTING.md), [governance](GOVERNANCE.md), and [code of conduct](CODE_OF_CONDUCT.md)

Historical records (ADRs, the changelog, and the v0.1 calibration and cross-mode results) still describe the earlier battery model under its former GB-BESS name. They should not be treated as validation of the current power-flow implementation.

## License and citation

Project code and contributor-authored synthetic scenarios are licensed under [Apache License 2.0](LICENSE); see [data licensing](DATA_LICENSES.md) for details. PSS®E is proprietary software subject to its own license.

Citation metadata is available in [CITATION.cff](CITATION.cff). Include the commit and component versions used when reporting results.
