# Data provenance

Licences for all sources are in [DATA_LICENSES.md](../../DATA_LICENSES.md).

## NGED LTDS Table 1 Circuit

The dataset is not in this repository. Only individual circuits' figures are used, and each scenario file names its circuit. The public scenarios, generated cases and episodes use the same Ryeford line. Their operating conditions are synthetic.

```yaml
dataset_name: NGED Long Term Development Statement, Table 1 Circuit (LTDS Tabular Model)
source: National Grid Electricity Distribution (NGED)
source_url: https://connecteddata.nationalgrid.co.uk/dataset/ltds-tabular-model
retrieval_date: 2026-12-03
licence: NGED Open Data Licence (dataset page checked 2026-12-13, https://commercial.nationalgrid.co.uk/open-data-licence)
data_dictionary: https://connecteddata.nationalgrid.co.uk/dataset/ltds-tabular-model/resource/7892e22f-e489-49fa-a582-b1384006e4e2
redistribution_status: attribution-required
required_attribution: "Supported by NGED Open Data"
transformation: Per circuit used, positive-sequence R1/X1 converted to ohms (% / 100 x kV^2 / 100) and the summer rating to MVA (sqrt(3) x kV x A / 1000). Circuits chosen by a stated rule per scenario (ADR-023).
original_units: R1 and X1 in percent on a 100 MVA base, Summer in amps (Table 1 Circuit data dictionary, checked 2026-12-13).
benchmark_units: ohms (resistance_ohm, reactance_ohm), MVA (mva_limit)
checksum: sha256 b299289eb4f951b7e1c6c710d8dca8979e9418745ceb539121f3005b4128c615 (ltds-table-1-circuit.csv as retrieved, 2,663,962 bytes)
benchmark_version: GB-PF 0.3 (pilot introduced during 0.2)
```

See [ADR-023](../archive/architecture/adr/ADR-023-real-gb-circuit-data.md) for how the circuit was chosen and [ADR-024](../archive/architecture/adr/ADR-024-licence-free-gb-pf.md) for its wider use.

## Synthetic scenarios

Every scenario file is marked `source_type: synthetic`. The [scenario catalogue](../archive/suites/gb-pf/SCENARIO_CATALOGUE.md) lists them.

## Adding a dataset

Record the source, retrieval date, licence, redistribution terms, attribution, transformation, units and checksum, using the fields above, before any data is committed.
