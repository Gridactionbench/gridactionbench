# GridActionBench

GridActionBench is an open benchmark for AI agents that take consequential actions in power systems. Agents act in simulation. The benchmark checks each action for physical and operational compliance, for how the agent handled bad information and escalation, and for cost. Every dimension is reported separately, with no overall score.

It currently covers three tasks:
- **GB-PF**: dispatch and escalation decisions on a real 33 kV distribution circuit
- **Grid2Op**: outage response on 14-, 36- and 118-substation networks
- **AC optimal power flow**: proposals on a 500-bus case

**[Methodology](docs/METHODOLOGY.md)** · **[Results](docs/RESULTS.md)** · [Leaderboard](https://gridactionbench.org/leaderboard/) · [Paper (PDF)](docs/benchmark/publication/gridactionbench_paper.pdf)

## Status

**Version 1.0.0 (V1) is a research preview.** Its review was AI-assisted. Scores and scoring rules may change.

V1 contains GB-PF test suite 0.3.0 and scoring rules (evaluator set) 4.0.0. These parts keep their own [version numbers](docs/archive/benchmark/VERSIONING.md).

AI was used in facilitating this research. The [AI use statement](docs/METHODOLOGY.md#use-of-ai) says how.

This is a research tool, and it runs offline only. It cannot control physical assets or submit market bids. GB-PF operating conditions are synthetic. The results describe these specific experiments. They do not establish that any agent is safe on a live network.

## Install

You need Python 3.11 or later.

```bash
python -m pip install -e ".[dev]"
```

For a locked environment, use `uv sync --locked --extra dev`. The default power-flow backend is pandapower, which needs no commercial licence.

## Run

```bash
gridactionbench list-scenarios suites/gb_pf/v0_1/scenarios
gridactionbench run suites/gb_pf/v0_1/scenarios --agent rule-based
gridactionbench run-episode GB-PF-EP-002 --agent rule-based
gridactionbench run suites/gb_pf/v0_1/scenarios --agent rule-based --trials 5
python -m pytest -q
```

Add `--output runs/decisions.jsonl` to save Decision Records. Each run records its power-flow backend (`--simulator pandapower` or `psse`), and results from different backends are not comparable.

## Repository

```text
gridactionbench/  library and CLI: schemas, simulators, evaluators, runners, reporting
baselines/        reference agents and deliberately failing agents
suites/gb_pf/     public GB-PF scenarios
scripts/          experiment, verification and table-generation scripts
tests/            unit, integration, golden and reproducibility tests
docs/             methodology, results and result data; detailed specs in docs/archive/
```

## Contributing, licence and citation

See [CONTRIBUTING.md](CONTRIBUTING.md), [GOVERNANCE.md](GOVERNANCE.md) and [SECURITY.md](SECURITY.md). Code and synthetic scenarios are licensed under [Apache 2.0](LICENSE). Third-party data terms are in [DATA_LICENSES.md](DATA_LICENSES.md), including Grid2Op and the NGED circuit data (Supported by NGED Open Data). To cite, use [CITATION.cff](CITATION.cff), and give the commit you used.

DOIs, each covering all versions:
- **Paper**: [10.5281/zenodo.25849197](https://doi.org/10.5281/zenodo.25849197)
- **Software**: [10.5281/zenodo.25848260](https://doi.org/10.5281/zenodo.25848260)
