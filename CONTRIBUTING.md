# Contributing to GridActionBench

Thank you for considering a contribution. See `GOVERNANCE.md` for roles and decision-making, and `docs/archive/project/PID.md` / `docs/archive/benchmark/BENCHMARK_CARD.md` for what this project is trying to accomplish.

## Project status and useful contributions

GridActionBench provides an executable framework for evaluating consequential agent actions in dynamic systems, with power-system tasks as its first implementation. Its public experiments and remaining validation gates are described in the root README and `docs/archive/project/DEFINITION_OF_DONE.md`. The highest-value contributions are:

- Review of the specification documents (`docs/`) — especially from energy-domain and benchmark-methodology perspectives (see `docs/archive/research/EXPERT_REVIEW_CHECKLIST.md` for the kind of critical feedback most useful).
- Identification of gaps, errors, or unjustified assumptions in the specification — the maintainer tracks these internally; open an issue describing what you found rather than expecting a public assumptions register to check against (see `docs/archive/benchmark/PUBLIC_PRIVATE_POLICY.md` for why some internal review material is not published).
- The code-level contributions listed below, which now have working implementations to build on rather than a blank slate.

## What you can contribute

- **Scenarios** — new or improved scenario definitions, following the schema in `docs/archive/architecture/DATA_MODEL.md` and the review ladder in `docs/archive/suites/gb-pf/SCENARIO_CATALOGUE.md` (DRAFT → ENGINEERING_REVIEWED → BENCHMARK_REVIEWED → VERIFIED).
- **Evaluators** — new or improved evaluator specifications/implementations, following the format in `docs/archive/suites/gb-pf/EVALUATION_SPEC.md`.
- **Simulator adapters** — validate or extend `PSSESimulatorAdapter`, following [ADR-018](docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md) and the [runtime validation gates](docs/archive/testing/RUNTIME_VALIDATION.md).
- **Agent adapters** — new reference or provider-specific agent implementations, per `docs/archive/architecture/adr/ADR-004-agent-abstraction.md`. No provider is privileged in the core benchmark.
- **Datasets** — proposed real-world data sources, always with a complete provenance record (`docs/archive/architecture/DATA_MODEL.md`, "Data provenance record") and confirmed licensing before any data is committed (`docs/archive/architecture/adr/ADR-012-data-provenance.md`).
- **Documentation and research** — corrections, expansions, or challenges to any specification or research document.

## Start a contribution

Open an issue before substantial changes to task design, scoring, datasets or simulator behaviour. For a code change, work from a current branch, make one focused change, add or update meaningful tests, and run `python -m pytest -q`. Include the command and result in the pull request. Documentation and research contributions should identify the evidence or source they update. Do not include provider keys, private holdouts or raw private evaluation records.

Use the issue forms for bug reports and benchmark proposals. Pull requests should state the problem, the resulting behaviour, relevant tests, and whether benchmark results or versions are affected. See `GOVERNANCE.md` before changing an official benchmark task or metric.

## Rules for changes affecting official benchmark behaviour

See `GOVERNANCE.md`, "Changes affecting official benchmark behaviour" — a required sequence of proposal, rationale, impact assessment, tests, maintainer approval, documentation, and a versioning decision. This applies to scenarios, evaluators, schemas, and scoring logic; it does not apply to typo fixes, non-normative documentation clarifications, or purely additive documentation (e.g., a new research note) that does not change any scored behaviour.

## What we will not accept

- Scenario or evaluator changes without a stated rationale and impact assessment.
- Real datasets without a complete, confirmed-licence provenance record.
- Code or scenario content copied from another project without independently verified licence compatibility (see `docs/archive/research/PRIOR_ART.md` §8 for why this is treated carefully in this project specifically).
- Any change that would give a component the ability to address a real, physical energy asset or operational system — see `docs/archive/architecture/SECURITY.md` and `SECURITY.md` (this file's root-level counterpart).

## Code of Conduct

All contributors are expected to follow `CODE_OF_CONDUCT.md`.

## License

By contributing, you agree that your contributions will be licensed under the project's Apache License 2.0 (`LICENSE`), and, for data contributions, under the terms documented in `DATA_LICENSES.md`.
