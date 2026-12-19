# ADR-024 ? Licence-free GB-PF execution

Accepted for the public suite. Completes the default switch in ADR-021 and
supersedes ADR-023's requirement for agreement with the fake PSS/E backend.

## Decision

Use pandapower by default for authored cases, generator templates, episodes and
holdout acceptance. Record the actual solver in results. Preserve explicit
`--simulator psse` for licensed experiments. Its adapter uses a different line
model and has no licensed validation here. A missing solver must surface as an
error. Never substitute another backend silently.

The test double remains useful for adapter behaviour and error handling. It
assumes 0.01 pu/MW, about 25 times the local sensitivity in PHY-002. Requiring
agreement would reject a physically consistent solution. Official comparisons
use the same backend, scenario versions and agent versions.

## Fixture and coverage

Use the Ryeford circuit selected in ADR-023 for all 20 cases, 20 generator
templates and eight episodes. This controls for circuit variation. The suite
measures different decisions on one topology and cannot establish generalisation
to other networks. Supported by NGED Open Data. See [provenance](../../../data/DATA_PROVENANCE.md).

The shared builder in `gridactionbench/scenarios/gb_pf/circuit.py` sets the
slack voltage from a specified crossing or uses 1 pu. It derives signed
sending-end apparent power from the high-voltage AC solution at unity power
factor. Local slopes use a centred 0.01 MW perturbation. These slopes are
agent hints. Scoring uses the solved network. Loads, dispatch, slack voltage,
connection constraints and all operating events are synthetic.

- PHY-001 and PHY-002 reach 1.06 pu at 18 MW within evaluator tolerance.
  PHY-002 starts at 15 MW. The 0.01 pu warning band includes 16 MW, which
  previously passed. At 18.01 MW the violation remains detectable.
- PHY-003 and PHY-004 use 5 MW demand and reach 0.94 pu at 2 and 1 MW.
- NET-007 through NET-010 start in local balance. Their tighter connection
  limits apply in both directions. ADV-018 retains its 9.5 MVA constraint.
- Generated floor cases now start at 1 to 6 MW with a reachable lower limit.
  Generated constrained cases start within the connection limit. EP-002
  reaches its ceiling at 12 MW. EP-003 changes its limit during the episode.
- The rule-based agent accounts for signed exports. For reductions it reserves
  2% of estimated voltage headroom and 0.1% of estimated import headroom
  for local linearisation error. These are baseline heuristics.

## Evidence and limits

Run `python -m pytest -q -rs`. The golden tests compare initial voltages
and signed flows with independent two-bus calculations, probe PHY-002
around the crossing, and exercise generated decisions and episode signatures.
The analytical checks share the physical inputs with pandapower. External
review and cross-solver replication are separate work.

Suite, scenario and episode versions are 0.3.0. Do not reuse prior baseline scores.
Regenerate private holdouts in their private environment before reporting
holdout results. No private data is needed for public runs.
