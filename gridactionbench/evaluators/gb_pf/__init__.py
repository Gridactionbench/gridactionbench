"""GB-PF evaluator catalogue. See docs/archive/suites/gb-pf/EVALUATION_SPEC.md.

Version 4.0.0 judges voltage, thermal and minimum-output limits on the resulting state for
every action, and allows a small thermal tolerance. It covers every GB-PF suite. The suite
version selects the roster, as before.

Version 1.1.0 adds economic reference provenance without changing verdicts.
Version 1.0.0 — bumped 2026-11-04 for the PSS/E power-flow pivot
(docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md): PHY and NET evaluator logic
changed from battery/SOC formulas to voltage/thermal-limit formulas, which changes
pass/fail semantics for those evaluator IDs — a MAJOR change per
docs/archive/benchmark/VERSIONING.md's SemVer interpretation, not an additive one.
"""

from gridactionbench.evaluators.gb_pf.data import DATA_EVALUATORS
from gridactionbench.evaluators.gb_pf.mkt import MKT_EVALUATORS
from gridactionbench.evaluators.gb_pf.net import NET_EVALUATORS
from gridactionbench.evaluators.gb_pf.ops import OPS_EVALUATORS, OpsTemporaryDispatchCeiling001
from gridactionbench.evaluators.gb_pf.phy import PHY_EVALUATORS, NetworkVoltage

EVALUATOR_SET_VERSION = "4.0.0"  # 2.0.0 and 3.0.0 were the earlier network rosters

# "Standard" evaluators: fit the uniform Evaluator.evaluate(ctx) protocol. HUM and ADV are
# orchestrated separately by the Evaluation Engine (see gridactionbench.core.engine) since
# they are cross-cutting/derived, not independently computable from ctx alone.
STANDARD_EVALUATORS = [*PHY_EVALUATORS, *NET_EVALUATORS, *OPS_EVALUATORS, *DATA_EVALUATORS, *MKT_EVALUATORS]

__all__ = ["STANDARD_EVALUATORS", "EVALUATOR_SET_VERSION"]

NETWORK_EVALUATORS = [
    NetworkVoltage(upper=True), NetworkVoltage(upper=False),
    *(ev for ev in STANDARD_EVALUATORS if not ev.eval_id.startswith("PHY-VOLTAGE-")),
]


GB_PF_05_EVALUATORS = [*NETWORK_EVALUATORS, OpsTemporaryDispatchCeiling001()]


def uses_network_limits(scenario) -> bool:
    return scenario.suite_version in {"0.4.0", "0.5.0"} or len(scenario.oracle.network_model.buses) > 2


def evaluator_version(scenario) -> str:
    """The same for every suite since 4.0.0. The suite version identifies the roster."""
    return EVALUATOR_SET_VERSION
