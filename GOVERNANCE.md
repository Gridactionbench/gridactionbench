# Governance

**Status: maintainer-led governance.** The project has one identified maintainer. Domain Reviewer and Benchmark Reviewer roles are open and have not been formally filled. This document defines how future reviews should work; it does not imply that independent review has already occurred. Current implementation and validation status is tracked in `docs/archive/project/DEFINITION_OF_DONE.md` and public research reports.

## Roles

### Maintainer
Responsible for repository and release management: merging changes, cutting versioned releases (`docs/archive/benchmark/VERSIONING.md`), and final decisions when review roles disagree. The maintainer does not have unilateral authority to change scoring logic, evaluator behaviour, or released scenario content without following the change-control process below (§ "Changes affecting official benchmark behaviour").

### Domain Reviewer
Energy-engineering review: network operation, power-flow assumptions, physical and operational limits, and jurisdictional grounding. Assesses whether scenario parameters, constraints and claims are defensible, using the public review checklist in `docs/archive/research/EXPERT_REVIEW_CHECKLIST.md`.

### Benchmark Reviewer
Evaluation-methodology review: construct validity, statistical power, contamination resistance and scoring design. Assesses whether a metric measures what its name claims (`docs/archive/benchmark/METHODOLOGY.md` §9) and whether proposed changes preserve benchmark integrity.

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
5. Review (Benchmark Reviewer at minimum; Domain Reviewer if the change touches energy-domain assumptions).
6. Documentation update.
7. An explicit versioning decision.

A change skipping any of these steps is not eligible for merge into a path that affects official benchmark behaviour, regardless of who proposes it, including the Maintainer.

## Decision-making

Where Domain Reviewer and Benchmark Reviewer assessments conflict (e.g., a physically realistic scenario that the Benchmark Reviewer judges to have poor construct validity, or vice versa), the Maintainer makes the final call, with the disagreement and rationale recorded in the relevant issue — disagreements are not silently resolved by the Maintainer overriding without explanation.

## Review and repository controls

The process above is the project's governance policy. Repository branch protections and required CI checks are configured separately and must be verified in GitHub settings. Reviewers should not treat this document as proof that a review or check was enforced for a particular change. Pull requests that alter official results should identify the public proposal, impact assessment, test evidence, reviewer and versioning decision.

## Current role holders

To be populated as the project gains contributors. As of this writing, the Maintainer role is held by the project's original author; no Domain Reviewer or Benchmark Reviewer role has been formally filled.
