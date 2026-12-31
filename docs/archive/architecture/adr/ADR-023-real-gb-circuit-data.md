# ADR-023: Real GB circuit data

**Status:** Accepted. [ADR-024](ADR-024-licence-free-gb-pf.md) extends it to the whole suite

## Decision

Take line impedance and rating from National Grid Electricity Distribution's Long Term Development Statement, Table 1 Circuit, at 33 kV. Supported by NGED Open Data. Only the figures for the circuit used are copied. The [provenance record](../../../data/DATA_PROVENANCE.md) gives the source and checksum.

- **Units:** ohms = % / 100 × kV² / 100. MVA = √3 × kV × A / 1000. Ratings are for summer, the most restrictive season.
- **Voltage limits:** ±6%, from regulation 27(3)(c) of the Electricity Safety, Quality and Continuity Regulations 2002. That gives 0.94 to 1.06 pu.
- **Circuit selection:** a fixed rule, not hand-picking. Take unchanged 33 kV circuits with numeric R1 above 0, X1, length and a summer rating of at least 450 A. Sort by R1, Node 1, Node 2 and Circuit Code. Use the row at index floor(0.9 × (n − 1)), where n = 918.
- **Result:** circuit JAVP3_#1L5 to RYEF3_23L5 (Ryeford), R 0.4769 ohm, X 0.9231 ohm, 37.27 MVA.

The operating point, local load, generator limits and ramp rates are synthetic.

## Known limits of the PSS®E path

- It uses a fixed branch impedance instead of the scenario's.
- It may hold the generator bus voltage fixed, which would stop the voltage checks from failing.
