# Contributing

Contributions are welcome. [GOVERNANCE.md](GOVERNANCE.md) explains how decisions are made.

## What you can contribute

- **Scenarios**, using the [scenario fields](docs/archive/architecture/DATA_MODEL.md) and the [catalogue](docs/archive/suites/gb-pf/SCENARIO_CATALOGUE.md).
- **Evaluators**, following the [evaluation specification](docs/archive/suites/gb-pf/EVALUATION_SPEC.md).
- **Simulator adapters**, including validation of the PSS®E adapter ([ADR-018](docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md), [validation gates](docs/archive/testing/RUNTIME_VALIDATION.md)).
- **Agent adapters**. No provider is privileged ([ADR-004](docs/archive/architecture/adr/ADR-004-agent-abstraction.md)).
- **Datasets**, with a confirmed licence and a [provenance record](docs/data/DATA_PROVENANCE.md).
- **Corrections** to the documentation, assumptions or results.

## How to contribute

1. Open an issue before a substantial change to tasks, scoring, datasets or simulators.
2. Make one focused change, with tests.
3. Run `python -m pytest -q` and include the result in the pull request.
4. Say whether benchmark results or versions are affected. If they are, follow the steps in [GOVERNANCE.md](GOVERNANCE.md#changes-affecting-official-benchmark-behaviour).

Never include provider keys, private holdouts or raw private evaluation records.

## What we will not accept

- Scenario or evaluator changes without a rationale and an impact assessment.
- Data without a confirmed licence and provenance record.
- Code or scenarios copied from a project with an incompatible or unverified licence.
- Anything that could address a real energy asset or operational system. See the [security design](docs/archive/architecture/SECURITY.md).

Contributors must follow the [Code of Conduct](CODE_OF_CONDUCT.md). Contributions are licensed under [Apache 2.0](LICENSE), with data under the terms in [DATA_LICENSES.md](DATA_LICENSES.md).
