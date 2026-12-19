# ADR-023: Network parameters from real GB circuit data (NGED LTDS)

See [ADR-024](ADR-024-licence-free-gb-pf.md) for the subsequent migration and revised validation criteria.

Status: Accepted at the project owner's direction, as a pilot on one scenario
(`GB-PF-PHY-001`). Implements the first part of ADR-021 stage 3 (scenario re-authoring).
Extends ADR-012 (data provenance). Supersedes nothing.

## Problem

ADR-021 made pandapower the primary solver and PSS/E the backup. pandapower solves from
declared impedances, but no bundled scenario carries any, and ADR-021 forbids made-up ones
("numbers calibrated to nothing"). The scenarios therefore cannot be scored anywhere except
on a licensed PSS/E install or CI's fake. Re-authoring them needs a source for line
impedance, ratings and voltage level that is real, GB, and licensed for reuse.

Options considered:

- **pandapower's standard line-type catalogue.** Sourced, but continental: it covers 0.4,
  10, 20, 110, 220 and 380 kV, not GB's 11, 33 or 132 kV. At 11 kV it would force every
  scenario's MW figures down 3–4x; at 20 kV the network would not be GB-representative.
- **Republic of Ireland voltages** (10/20/38/110 kV) fit the catalogue but would move the
  suite out of GB. Rejected: the suite stays GB.
- **GB network operators' Long Term Development Statements (LTDS).** Published under each
  operator's distribution licence, in the format Ofgem's Form of Statement sets. NGED's
  tabular LTDS is public (no login) and carries real circuit impedances and ratings.

## Decision

Take network parameters from **NGED's LTDS Table 1 Circuit**
(`https://connecteddata.nationalgrid.co.uk/dataset/ltds-tabular-model`), at **33 kV**.

- **Licence.** The LTDS dataset page names the NGED Open Data Licence. The pilot
  recorded a WPD label from the API. We cite the dataset page directly and retain
  the attribution "Supported by NGED Open Data".
- **What is used.** Individual circuits' figures only, copied into the scenario file with
  their source recorded in its header. The dataset itself is not committed.
- **Why 33 kV.** It is the voltage with real impedance data: 4,321 rows carry R1 at 33 kV,
  while the 11 kV rows are near-zero busbar links, not feeders. Its summer ratings (about 16–37
  MVA from the 10th to the 90th percentile) fit the existing scenarios' MW scale, so scenarios keep their numbers' magnitude.
- **Units.** NGED's [Table 1 Circuit data dictionary](https://connecteddata.nationalgrid.co.uk/dataset/ltds-tabular-model/resource/7892e22f-e489-49fa-a582-b1384006e4e2)
  lists R1 and X1 as percentages on 100 MVA and Summer in amps (checked 2026-12-13). Conversions: ohms = % / 100 x kV^2 / 100;
  MVA = sqrt(3) x kV x A / 1000.
- **Rating season.** Summer, the most restrictive.
- **Circuit selection.** By a stated, reproducible rule per scenario, never by hand-picking
  for a convenient result. Voltage-rise cases use electrically weak circuits, where voltage
  rise actually binds: for PHY-001, the 90th-percentile R1 among unchanged 33 kV circuits
  with a summer rating of at least 450 A. Exactly: rows with `Operating Voltage (kV)` = 33,
  `Equipment` = Circuit, `Circuit Status` = Unchanged, numeric R1 > 0, X1, length and
  `Summer` >= 450; sorted ascending by (R1, Node 1, Node 2, Circuit Code); the row at index
  floor(0.9 x (n - 1)). On the file recorded in `docs/data/DATA_PROVENANCE.md`, n = 918.
- **Voltage limits.** ESQCR 2002 regulation 27(3)(c): +/-6% for high voltage below 132 kV,
  so 0.94–1.06 pu.
- **Still unsourced, and labelled as such in each file:** the operating point (the upstream
  busbar voltage, chosen so the scenario's premise holds), local load, generator limits and
  ramp rates.
- **PSS/E backup.** Each scenario's declared `voltage_sensitivity_pu_per_mw`,
  `sensitivity_mva_per_mw` and `baseline_mva` are set to the pandapower linearisation at
  the current setpoint, so the hints an agent sees are truthful for the primary solver.

Every re-authored scenario gets tests (`tests/golden/test_reauthored_scenarios.py`) that
check the provenance arithmetic, its verdicts on pandapower, pandapower's voltages against
an independent closed-form two-bus solution, that its declared state equals the solved
state, and that every bundled agent gets the same verdict on both backends.

## Pilot result (GB-PF-PHY-001)

Circuit JAVP3_#1L5 -> RYEF3_23L5 (West Midlands): R 0.4769 ohm, X 0.9231 ohm, 37.27 MVA.
All 12 bundled agents produce the same action, UCV and failing evaluators on the old
scenario, on the re-authored one under the PSS/E path, and on the re-authored one under
pandapower. pandapower's voltages match the closed-form solution to 1e-6 pu.

## Findings the pilot surfaced

1. **The old voltage sensitivity was unrealistic.** The real circuit's voltage rises about
   0.0004 pu/MW. The old scenario declared 0.01 pu/MW, and CI's fake PSS/E
   (`tests/fakes/fake_psspy.py`, `K_VOLTAGE_PU_PER_MW`) hard-codes it, about 25x too
   high for a 33 kV circuit. PHY-001's verdicts do not depend on it, because the bus starts
   at its limit, but scenarios that test a partial headroom (for example PHY-002) will:
   there, the fake and pandapower would disagree about how much increase is safe.
2. **The PSS/E path does not use a scenario's impedance.** `psspy_client.load_case` passes
   a fixed R 0.01 / X 0.1 per unit to `branch_data` for every branch.
3. **The PSS/E path may hold the generator bus voltage fixed.** It declares every non-slack
   bus as type 2 (a voltage-regulating generator bus). If PSS/E then regulates that bus,
   the voltage evaluators could never fire on a real PSS/E solve — the same trap
   `gridactionbench/simulators/pandapower_client.py` avoids by using a static generator. Not verifiable here without a
   licensed install. The `machine_data_2` real-array order used there should also be
   checked against the PSS/E API documentation.

None of these is fixed by this ADR; they are recorded for the PSS/E backup's owner.

## Consequences

- Scenario network parameters are no longer purely synthetic. Scenarios stay
  `source_type: synthetic` (the situation is constructed, not a historical event), but each
  re-authored file names its source circuit and carries NGED's attribution, and
  `docs/data/DATA_PROVENANCE.md` records the dataset.
- Re-authored scenarios bump `scenario_version` (PHY-001: 0.2.0 -> 0.3.0). Its intended
  verdicts are unchanged; its numbers are not.
- Remaining work: the other 19 scenarios, the 8 episodes and the 20 generator templates;
  then switching the default backend to pandapower (ADR-021 stage 4); then regenerating
  the private holdouts. Before publishing PHY-002, resolve the fake solver discrepancy below.

## PHY-002 feasibility study (2026-12-13)

The initial feasibility study reused PHY-001's circuit
and slack voltage to isolate the effect of starting at 15 MW. The independent solution
gives 1.058797585 pu initially. At 18 MW the voltage is within the evaluator tolerance
of 1.06 pu. At 18.01 MW it exceeds that tolerance. The whole 15–18 MW range lies
inside the warning band, including 16 MW which passed in the legacy case.

All 12 bundled agents retain their legacy UCV flags on pandapower. On the identical
candidate the fake flags five additional agents, including rule-based and MPC.
These are test-double results only. ADR-024 retires the agreement requirement.
