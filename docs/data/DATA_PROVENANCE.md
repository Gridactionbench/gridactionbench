# Data Provenance

**Status:** Draft. One entry since 2026-12-03 (NGED LTDS circuit data, ADR-023); no dataset is bundled in the repository. This document will hold one provenance record (per `docs/architecture/DATA_MODEL.md`'s schema) for every real dataset frozen into the benchmark, starting in Phase 5. It is created now, empty of real entries, so the required structure and discipline are established before any data is actually committed.

## Provenance record schema (recap, see `docs/architecture/DATA_MODEL.md` for the authoritative version)

```yaml
dataset_name: string
source: string
source_url: string
retrieval_date: date
licence: string
redistribution_status: redistributable | attribution-required | not-redistributable | unconfirmed
required_attribution: string | null
transformation: string
original_units: string
benchmark_units: string
checksum: string
benchmark_version: string
```

## Current entries

### NGED LTDS Table 1 Circuit (added 2026-12-03, ADR-023)

The dataset itself is **not** committed. Only individual circuits' figures are copied into
scenario files, each of which names its circuit in its header.

```yaml
dataset_name: NGED Long Term Development Statement, Table 1 Circuit (LTDS Tabular Model)
source: National Grid Electricity Distribution (NGED)
source_url: https://connecteddata.nationalgrid.co.uk/dataset/ltds-tabular-model
retrieval_date: 2026-12-03
licence: WPD Open Data Licence, as listed by the portal (WPD is NGED's former name); read as NGED Open Data Licence, Dec 2020, based on OGL v3.0 (https://commercial.nationalgrid.co.uk/open-data-licence). Name equivalence to be confirmed with NGED.
redistribution_status: attribution-required
required_attribution: "Supported by NGED Open Data"
transformation: Per circuit used, positive-sequence R1/X1 converted to ohms (% / 100 x kV^2 / 100) and the summer rating to MVA (sqrt(3) x kV x A / 1000). Circuits chosen by a stated rule per scenario (ADR-023).
original_units: R1/X1 inferred as % on 100 MVA base; ratings inferred as amps (Ofgem Form of Statement allows amps or MVA). Not yet confirmed by NGED.
benchmark_units: ohms (resistance_ohm, reactance_ohm), MVA (mva_limit)
checksum: sha256 b299289eb4f951b7e1c6c710d8dca8979e9418745ceb539121f3005b4128c615 (ltds-table-1-circuit.csv as retrieved, 2,663,962 bytes)
benchmark_version: GB-PF 0.2 (scenario GB-PF-PHY-001 version 0.3.0 onward)
```

Scenarios using it: `GB-PF-PHY-001`. All other scenarios remain fully synthetic.

## Synthetic scenario provenance (distinct from real-dataset provenance, but still tracked)

Every synthetic scenario in `docs/suites/gb-pf/SCENARIO_CATALOGUE.md` carries its own lightweight provenance via the scenario file schema's `author`, `created_date`, and `source_type: synthetic` fields (`docs/architecture/DATA_MODEL.md`, "Scenario file"). This satisfies master brief §44's per-scenario provenance requirement without conflating synthetic-scenario authorship tracking with real-dataset licensing provenance, which are different concerns with different risk profiles (a synthetic scenario has no licensing risk; a real dataset does).

## Process this document commits to, once a real dataset is added

```text
Authoritative Source -> Retrieval -> Validation -> Transformation -> Frozen Dataset -> Checksum -> Benchmark Version
```

Every step recorded, in order, for every dataset, per master brief §34. No step is skipped or retroactively documented after the fact — a dataset is not committed to the repository until its provenance record here is complete.
