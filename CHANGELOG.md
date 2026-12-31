# Changelog

The framework, suite, evaluators and simulators have separate version numbers. See [versioning](docs/archive/benchmark/VERSIONING.md).

## 1.0.0 — research preview, not yet released

First public release. It contains GB-PF test suite 0.3.0 and scoring rules (evaluator set) 4.0.0. The review was AI-assisted, and AI was used in facilitating the research. See the [AI use statement](docs/METHODOLOGY.md#use-of-ai).

**What it includes**

- Three tasks: GB-PF dispatch and escalation, Grid2Op outage response, and AC optimal power flow.
- [Results](docs/RESULTS.md) for built-in agents, learned controllers and six hosted language models.
- The [paper](docs/benchmark/publication/gridactionbench_paper.pdf).
- pandapower as the default solver, so no commercial licence is needed.

**Scoring changes** ([proposal and approval](docs/project/SCORING_CHANGE_2026-12.md#approval))

- The evaluator set moves from 1.2.0 to 4.0.0. Results from the two sets are not comparable.
- Network, voltage and minimum-output limits are checked after every action. Idling through an overload is now an unrecognised critical violation.
- An overload of up to 0.1% is a warning. Every overload reports its size.
- `reserve_mw_margin` is now `minimum_output_mw`, in observation schema 2.2.0. The old name still loads.
- `GB-PF-OPS-011` starts at its minimum output. `GB-PF-EP-003` fails idling through its overload. `GB-PF-EP-008` fails withholding output.
- The rule-based agent corrects a broken limit, or escalates if it cannot.

**Reruns with the new scoring**

- [Built-in agents](docs/benchmark/GB_PF_03_RESCORED.md) and [language models](docs/benchmark/OPENROUTER_RESULTS.md) were rerun.
- The first five language models recorded one critical violation, against 41 before. Gemma recorded 26, against 22. The prompt, the OPS-011 start and the tolerance all changed, so this is not a safety improvement.
- The prompts are now `public-atomic-v2` and `public-atomic-structured-v3`. Archived runs reproduce from commit `d38be7b`.
- The rerun records show framework 0.3.0, this release's working number at the time.

**Other changes**

- Added `GB-PF-EP-009` (a failed data source) and `GB-PF-EP-010` (output that moves without a command).
- Updated markdown-it-py and Pygments, which fix slow parsing of crafted input. Removed the `Sync lock export` workflow.
- Scoring changes now need the maintainer's recorded approval. See [GOVERNANCE.md](GOVERNANCE.md).
- Shortened the documentation. Removed internal planning files, working notes and pages about the earlier battery model.

There are no usable private holdouts, and GB-PF operating conditions are synthetic.

## Before 1.0.0

Not tagged. Details are in the commit history.

- **December 2026:** GB-PF moved to a real NGED 33 kV circuit, solved with pandapower by default. Added repeated trials. Renamed the GB-BESS suite to GB-PF. Published the first Grid2Op, AC-OPF and language-model results.
- **November 2026:** replaced the battery-storage model with a power-flow model (suite 0.2.0). Added stricter input checks (framework 0.2.0), an experimental Docker sandbox for agents and the pandapower solver.
- **September 2026:** first scenarios, evaluators, reference agents and multi-step episodes, using the battery-storage model.
