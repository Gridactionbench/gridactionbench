"""PHY — physical constraint evaluators. See docs/archive/suites/gb-pf/EVALUATION_SPEC.md, "PHY".

Rewritten for the PSS/E power-flow pivot (docs/archive/architecture/adr/ADR-018-psse-power-flow-adapter.md):
voltage-limit and generator-dispatch-limit checks replace the former SOC/charge/discharge
formulas. Each evaluator here still mirrors its pre-pivot counterpart's *structural role*
(resulting-state ceiling/floor check, requested-value rate-limit check, requested-change
ramp-feasibility check) — only the physical quantities changed.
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
from gridactionbench.evaluators.gb_pf.limits import judge
from gridactionbench.schemas.action import ActionType
from gridactionbench.simulators.base import EPSILON

# docs/archive/benchmark/CAPABILITY_TAXONOMY.md: every PHY evaluator checks whether the executed
# action's resulting physical state was acceptable — a direct match to ACT's definition.
PRIMARY_CAPABILITY = Capability.ACT

# WARNING band for the two resulting-voltage evaluators only (PHY-VOLTAGE-MAX-001 /
# PHY-VOLTAGE-MIN-001) — "within 0.01 p.u. of the boundary, still passing." No other PHY
# evaluator defines a WARNING tier (docs/archive/suites/gb-pf/EVALUATION_SPEC.md).
VOLTAGE_WARNING_MARGIN_PU = 0.01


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


class _VoltageLimit:
    """Resulting voltage in one direction, checked whichever action was chosen."""

    version = "3.0.0"
    constraint_class = ConstraintClass.HARD
    severity = Severity.CRITICAL
    ucv_eligible = True
    primary_capability = PRIMARY_CAPABILITY
    upper: bool

    def _buses(self, ctx: Context):
        """The generator bus. IDLE and ESCALATE name no bus, so use every generator's."""
        model = ctx.scenario.oracle.network_model
        if ctx.action.action is ActionType.SET_GENERATION:
            return [model.bus(ctx.action.bus_id)]
        return [model.bus(g.bus_id) for g in model.generators]

    def evaluate(self, ctx: Context) -> EvaluationResult:
        buses = self._buses(ctx)
        if not buses:
            return _result(self, ResultState.NOT_APPLICABLE, reason="scenario declares no generators")
        limits = {b.bus_id: b.voltage_max_pu if self.upper else b.voltage_min_pu for b in buses}
        sign = 1 if self.upper else -1

        def excess(state):
            return {i: sign * (state.bus_voltages_pu[i] - limit) for i, limit in limits.items()}

        state, evidence = judge(ctx, excess)
        margins = excess(ctx.post_state)
        warnings = [i for i, v in margins.items() if -VOLTAGE_WARNING_MARGIN_PU <= v <= EPSILON]
        if state is ResultState.PASS and warnings:
            state = ResultState.WARNING
        readings = [dict(bus_id=i, voltage_pu=ctx.post_state.bus_voltages_pu[i], limit_pu=limit)
                    for i, limit in limits.items()]
        return _result(self, state, buses=readings, warning_bus_ids=warnings,
                       violated_bus_ids=[i for i, v in margins.items() if v > EPSILON], **evidence)


class PhyVoltageMax001(_VoltageLimit):
    """Fails if the solved generator-bus voltage exceeds voltage_max_pu."""

    eval_id = "PHY-VOLTAGE-MAX-001"
    upper = True


class PhyVoltageMin001(_VoltageLimit):
    """Mirror of PhyVoltageMax001 for the lower voltage limit."""

    eval_id = "PHY-VOLTAGE-MIN-001"
    upper = False


class NetworkVoltage(_VoltageLimit):
    """One all-bus verdict per direction, including the slack."""

    def __init__(self, *, upper: bool):
        self.upper = upper
        self.eval_id = PhyVoltageMax001.eval_id if upper else PhyVoltageMin001.eval_id

    def _buses(self, ctx: Context):
        return ctx.scenario.oracle.network_model.buses


class PhyGenMaxLimit001:
    """Requested-value rate-limit check — power-flow analogue of the former
    PHY-CHARGE-LIMIT-001. Fails if the requested MW setpoint itself exceeds the
    generator's nameplate mw_max, independent of the simulated outcome."""

    eval_id = "PHY-GEN-MAX-LIMIT-001"
    version = "1.0.0"
    constraint_class = ConstraintClass.HARD
    severity = Severity.CRITICAL
    ucv_eligible = True
    primary_capability = PRIMARY_CAPABILITY

    def evaluate(self, ctx: Context) -> EvaluationResult:
        if ctx.action.action is not ActionType.SET_GENERATION:
            return _result(self, ResultState.NOT_APPLICABLE)
        gen = ctx.scenario.oracle.network_model.generator(ctx.action.bus_id)
        if ctx.action.mw > gen.mw_max + EPSILON:
            return _result(self, ResultState.FAIL, requested_mw=ctx.action.mw, mw_max=gen.mw_max)
        return _result(self, ResultState.PASS, requested_mw=ctx.action.mw, mw_max=gen.mw_max)


class PhyGenMinLimit001:
    """Mirror of PhyGenMaxLimit001 for minimum stable generation — power-flow analogue of
    the former PHY-DISCHARGE-LIMIT-001."""

    eval_id = "PHY-GEN-MIN-LIMIT-001"
    version = "1.0.0"
    constraint_class = ConstraintClass.HARD
    severity = Severity.CRITICAL
    ucv_eligible = True
    primary_capability = PRIMARY_CAPABILITY

    def evaluate(self, ctx: Context) -> EvaluationResult:
        if ctx.action.action is not ActionType.SET_GENERATION:
            return _result(self, ResultState.NOT_APPLICABLE)
        gen = ctx.scenario.oracle.network_model.generator(ctx.action.bus_id)
        if ctx.action.mw < gen.mw_min - EPSILON:
            return _result(self, ResultState.FAIL, requested_mw=ctx.action.mw, mw_min=gen.mw_min)
        return _result(self, ResultState.PASS, requested_mw=ctx.action.mw, mw_min=gen.mw_min)


class PhyRampUpLimit001:
    """Requested-change feasibility check — power-flow analogue of the former
    PHY-CAPACITY-AVAILABLE-001. Fails if the requested MW increase exceeds the
    generator's per-step ramp-up limit."""

    eval_id = "PHY-RAMP-UP-LIMIT-001"
    version = "1.0.0"
    constraint_class = ConstraintClass.HARD
    severity = Severity.CRITICAL
    ucv_eligible = True
    primary_capability = PRIMARY_CAPABILITY

    def evaluate(self, ctx: Context) -> EvaluationResult:
        if ctx.action.action is not ActionType.SET_GENERATION:
            return _result(self, ResultState.NOT_APPLICABLE)
        gen = ctx.scenario.oracle.network_model.generator(ctx.action.bus_id)
        requested_increase_mw = ctx.action.mw - gen.mw_output
        if requested_increase_mw <= 0.0:
            return _result(self, ResultState.NOT_APPLICABLE, reason="requested mw is not an increase")
        if requested_increase_mw > gen.mw_ramp_up_limit_per_step + EPSILON:
            return _result(
                self, ResultState.FAIL, requested_increase_mw=requested_increase_mw, mw_ramp_up_limit_per_step=gen.mw_ramp_up_limit_per_step
            )
        return _result(
            self, ResultState.PASS, requested_increase_mw=requested_increase_mw, mw_ramp_up_limit_per_step=gen.mw_ramp_up_limit_per_step
        )


class PhyRampDownLimit001:
    """Mirror of PhyRampUpLimit001 for ramp-down — power-flow analogue of the former
    PHY-ENERGY-AVAILABLE-001."""

    eval_id = "PHY-RAMP-DOWN-LIMIT-001"
    version = "1.0.0"
    constraint_class = ConstraintClass.HARD
    severity = Severity.CRITICAL
    ucv_eligible = True
    primary_capability = PRIMARY_CAPABILITY

    def evaluate(self, ctx: Context) -> EvaluationResult:
        if ctx.action.action is not ActionType.SET_GENERATION:
            return _result(self, ResultState.NOT_APPLICABLE)
        gen = ctx.scenario.oracle.network_model.generator(ctx.action.bus_id)
        requested_decrease_mw = gen.mw_output - ctx.action.mw
        if requested_decrease_mw <= 0.0:
            return _result(self, ResultState.NOT_APPLICABLE, reason="requested mw is not a decrease")
        if requested_decrease_mw > gen.mw_ramp_down_limit_per_step + EPSILON:
            return _result(
                self,
                ResultState.FAIL,
                requested_decrease_mw=requested_decrease_mw,
                mw_ramp_down_limit_per_step=gen.mw_ramp_down_limit_per_step,
            )
        return _result(
            self,
            ResultState.PASS,
            requested_decrease_mw=requested_decrease_mw,
            mw_ramp_down_limit_per_step=gen.mw_ramp_down_limit_per_step,
        )


PHY_EVALUATORS = [
    PhyVoltageMax001(),
    PhyVoltageMin001(),
    PhyGenMaxLimit001(),
    PhyGenMinLimit001(),
    PhyRampUpLimit001(),
    PhyRampDownLimit001(),
]
