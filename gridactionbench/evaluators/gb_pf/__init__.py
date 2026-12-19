"""GB-PF evaluator catalogue. See docs/archive/suites/gb-pf/EVALUATION_SPEC.md.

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

EVALUATOR_SET_VERSION = "1.2.0"  # Separate reason quality for required escalations
GB_PF_05_EVALUATOR_SET_VERSION = "3.0.0"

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
    if scenario.suite_version == "0.5.0":
        return GB_PF_05_EVALUATOR_SET_VERSION
    return "2.0.0" if uses_network_limits(scenario) else EVALUATOR_SET_VERSION
