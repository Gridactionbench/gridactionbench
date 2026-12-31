# Governance

**Status: maintainer-led governance.** The project has one maintainer, who approves changes and releases. Current implementation and validation status is tracked in the [project plan](docs/project/PROJECT_PLAN.md) and the public research reports.

## Roles

### Maintainer
Responsible for repository and release management: merging changes, cutting versioned releases (`docs/archive/benchmark/VERSIONING.md`), and final decisions on scoring. The maintainer does not have unilateral authority to change scoring logic, evaluator behaviour, or released scenario content without following the change-control process below (§ "Changes affecting official benchmark behaviour").

### Contributor
Anyone submitting code, scenarios, data, documentation, or research to the project. No special status is required to contribute — see `CONTRIBUTING.md`.

## Independence from commercial interests

GridActionBench operates independently of any proprietary platform (`docs/archive/project/PID.md` §3). No governance role is contingent on affiliation with any specific company, and no design decision may be made to favor a commercial product's roadmap over the benchmark's own research integrity. This is a standing constraint on the Maintainer role specifically, since that role has the most day-to-day influence over the project's direction.

## Changes affecting official benchmark behaviour

Per master brief §60, any change to scenarios, evaluators, schemas, or scoring logic that affects official benchmark results requires, in order:

1. A public issue or recorded proposal describing the change.
2. A stated rationale.
3. An impact assessment (which prior results does this affect? does it require a version bump, and at what level — `docs/archive/benchmark/VERSIONING.md`?).
4. Tests (unit/golden/regression as applicable — `docs/archive/testing/TEST_STRATEGY.md`).
5. The Maintainer's recorded approval. Merging a pull request that carries the proposal records it.
6. Documentation update.
7. An explicit versioning decision.

A change skipping any of these steps is not eligible for merge into a path that affects official benchmark behaviour, regardless of who proposes it, including the Maintainer.

## Decision-making

The Maintainer makes the final call on proposals. Where someone objects to a proposal in its issue or pull request, the Maintainer records the decision and the reason there.

## Repository controls

The process above is the project's governance policy. Repository branch protections and required CI checks are configured separately and must be verified in GitHub settings. Pull requests that alter official results should identify the public proposal, impact assessment, test evidence, Maintainer approval and versioning decision.

## Current role holders

The Maintainer role is held by the project's original author.
