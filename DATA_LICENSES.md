# Data Licenses

This file summarizes the licensing status of all data used by GridActionBench. It is the top-level entry point; full provenance detail lives in `docs/data/DATA_PROVENANCE.md` and source research in `docs/data/DATA_SOURCES.md`.

## Summary

**GB-PF v0.3 bundles no real-world third-party dataset.** Scenario situations are synthetic; since ADR-023, some scenarios' network parameters are individual circuits' figures taken from NGED's LTDS (see "Real data used in scenarios", below). All scenario data is authored, synthetic, and tagged `source_type: synthetic` in every scenario file (see `docs/archive/suites/gb-pf/SCENARIO_CATALOGUE.md`).

Synthetic scenario data authored by GridActionBench contributors is licensed the same as the project's code — see `LICENSE` (Apache License 2.0) — unless a future dataset-specific licence is required (e.g. if a real, third-party-sourced dataset is ever added, per the process in `docs/data/DATA_PROVENANCE.md`, its licence will be documented here as a distinct entry, separate from the code licence).

## Real data used in scenarios

- **NGED Long Term Development Statement, Table 1 Circuit** — individual 33 kV circuits'
  impedance and rating, copied into the scenarios that name them in their file header
  and used by the generator and episode builder (ADR-024). NGED Open Data Licence (OGL v3.0-based). Attribution:
  **Supported by NGED Open Data**. The dataset itself is not bundled. See
  `docs/data/DATA_PROVENANCE.md` and ADR-023.

## Candidate future data sources under evaluation (not yet included)

| Source | Status |
|---|---|
| Elexon Insights Solution API (wholesale/balancing price data) | Freely accessible, no API key required (corrected 2026-09-08 — see `docs/data/DATA_SOURCES.md`, "Correction"). Redistribution/commercial-use licence terms not yet confirmed from primary source; not included. |
| DESNZ/GOV.UK publications | Used only as narrative/contextual citation (typically OGL-licensed); no bulk data included. |

## Policy

No dataset with an unconfirmed or unclear redistribution status will be committed to this repository. See `docs/archive/architecture/adr/ADR-012-data-provenance.md` for the full rationale.

This file will be updated whenever a real dataset is added, per the provenance process in `docs/data/DATA_PROVENANCE.md`.
