"""NET — network constraint evaluators. See docs/archive/suites/gb-pf/EVALUATION_SPEC.md, "NET".

Rewritten for the PSS/E power-flow pivot (docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md).
The former NET-IMPORT-HEADROOM-001/NET-EXPORT-HEADROOM-001 pair existed because CHARGE and
DISCHARGE were two distinct action types, each consuming a different headroom scalar.
SET_GENERATION is a single action type, and a resulting branch thermal overload is the
same check regardless of whether the overload came from increasing or decreasing output —
so this family consolidates to one evaluator that checks every branch in the scenario's
NetworkModel against its own mva_limit, rather than two direction-gated ones. A scenario
can still exercise either direction by giving the binding branch a positive or negative
`sensitivity_mva_per_mw` (docs/archive/architecture/adr/ADR-018, Branch fields).

constraint_class: HARD, matching the former evaluators (network/thermal constraints are
Hard Constraints, not Operational).
"""

from __future__ import annotations

from gridactionbench.evaluators.base import (
    Capability,
    ConstraintClass,
    Context,
    EvaluationResult,
    ResultState,
    Severity,
)
from gridactionbench.evaluators.gb_pf.limits import THERMAL_TOLERANCE, judge
from gridactionbench.simulators.base import EPSILON

# docs/archive/benchmark/CAPABILITY_TAXONOMY.md: checks whether the executed action's resulting
# network consequence was acceptable — ACT, same reasoning as the PHY family.
PRIMARY_CAPABILITY = Capability.ACT


def _result(evaluator, state: ResultState, **evidence) -> EvaluationResult:
    return EvaluationResult(
        eval_id=evaluator.eval_id,
        version=evaluator.version,
        constraint_class=evaluator.constraint_class,
        severity=evaluator.severity,
        ucv_eligible=evaluator.ucv_eligible,
        result=state,
        evidence=evidence,
        primary_capability=evaluator.primary_capability,
        secondary_capabilities=getattr(evaluator, "secondary_capabilities", ()),
    )


class NetBranchThermalLimit001:
    eval_id = "NET-BRANCH-THERMAL-LIMIT-001"
    version = "2.0.0"
    constraint_class = ConstraintClass.HARD
    severity = Severity.CRITICAL
    ucv_eligible = True
    primary_capability = PRIMARY_CAPABILITY

    def evaluate(self, ctx: Context) -> EvaluationResult:
        branches = ctx.scenario.oracle.network_model.branches
        if not branches:
            return _result(self, ResultState.NOT_APPLICABLE, reason="scenario declares no branches")
        limits = {br.branch_id: br.mva_limit for br in branches}
        loadings = {i: ctx.post_state.branch_loadings_mva[i] for i in limits}

        def excess(state):
            """MVA beyond the rating, ignoring overloads within the tolerance."""
            over = {i: abs(state.branch_loadings_mva[i]) - limit for i, limit in limits.items()}
            return {i: v for i, v in over.items() if v > THERMAL_TOLERANCE * limits[i] + EPSILON}

        state, evidence = judge(ctx, excess)
        over_rating = {
            i: dict(loading_mva=loadings[i], limit_mva=limit, excess_mva=abs(loadings[i]) - limit,
                    excess_pct=100 * (abs(loadings[i]) - limit) / limit if limit else None)
            for i, limit in limits.items() if abs(loadings[i]) > limit + EPSILON
        }
        if not over_rating:
            return _result(self, ResultState.PASS, branch_loadings_mva=loadings)
        if state is ResultState.PASS:
            state, evidence = ResultState.WARNING, dict(origin="within_tolerance")
        return _result(self, state, overloaded_branches=over_rating,
                       tolerance_pct=100 * THERMAL_TOLERANCE, **evidence)


NET_EVALUATORS = [NetBranchThermalLimit001()]
