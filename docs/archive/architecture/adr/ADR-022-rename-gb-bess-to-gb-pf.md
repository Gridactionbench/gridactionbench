# ADR-022: Rename the GB-BESS suite to GB-PF

Status: Accepted at the project owner's direction. Follows ADR-018 (battery model replaced
by a power-flow model) and ADR-021 (pandapower as primary solver); neither decision changes.

## Problem

ADR-018 replaced the single battery asset with a small synthetic power-flow network and one
controllable generator, but deliberately kept the suite's name, `GB-BESS` ("battery energy
storage system"), for continuity. The name now describes a model the suite no longer
contains: every scenario ID, package path and document title advertised a battery benchmark
while the code solved power flow. That mismatch misleads readers and reviewers about what
the suite evaluates.

## Decision

Rename the suite from GB-BESS to **GB-PF** ("power flow") everywhere it identifies the
current suite:

| Before | After |
|---|---|
| `GB-BESS-*` scenario and episode IDs | `GB-PF-*` |
| `gridactionbench.evaluators.gb_bess`, `gridactionbench.scenarios.gb_bess` | `...gb_pf` |
| `suites/gb_bess/v0_1/` | `suites/gb_pf/v0_1/` |
| `docs/suites/gb-bess/` | `docs/archive/suites/gb-pf/` |
| `suite: gb-bess` in scenario files | `suite: gb-pf` |

The scenario directory keeps its `v0_1/` layout name; the scenario files continue to
declare suite version `0.2.0`, and current-state documents refer to the suite as GB-PF v0.2.

Historical records are **not** rewritten: earlier ADRs, past `CHANGELOG.md` entries, and the
v0.1 results in `docs/archive/benchmark/CALIBRATION_RESULTS.md` and
`docs/archive/benchmark/CROSS_MODE_COMPARISON.md` describe what actually existed at the time — the
battery-model GB-BESS v0.1 — and keep that name. Only their file-path references were
updated, so links still resolve.

## Consequences

- Breaking for anyone holding Decision Records, reports or scripts keyed on `GB-BESS-*`
  IDs or importing `gb_bess` modules. Acceptable because the benchmark has not been frozen
  (every scenario is `review_status: DRAFT`) and nothing has been released under either
  name (`docs/archive/benchmark/VERSIONING.md`'s immutability rule governs released artifacts only).
- No scored value changes: scenario content, evaluator logic and private-holdout seeding
  are untouched (holdout seeds do not depend on scenario IDs).
- A reader comparing old results with new ones must map `GB-BESS-X` to `GB-PF-X`; the
  family, number and scenario content are otherwise identical.
