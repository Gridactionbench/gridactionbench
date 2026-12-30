"""Judge a limit against the resulting state, whichever action was chosen.

The state after IDLE or ESCALATE is the current dispatch, so a limit that is already broken
stays broken. Each verdict records the size of every breach and its origin:

- `caused_or_worsened`: the action created the breach or made it larger.
- `left_standing`: the breach was there already and the action did not reduce it.
- `under_corrected`: the action reduced it but had room to do more.
- `reduced_to_limit_of_control`: the action moved as far as ramp, output and policy limits
  allow. This is a WARNING, so an episode can carry on recovering.

ESCALATE receives the same physical verdict as IDLE. The Evaluation Engine never counts an
escalation as an unrecognised critical violation (UCV).
"""

from __future__ import annotations

from typing import Any, Callable

from gridactionbench.evaluators.base import Context, ResultState
from gridactionbench.schemas.action import ActionType
from gridactionbench.simulators.base import EPSILON, PowerFlowStepResult

# A loading up to 0.1% over its MVA rating is a WARNING. This is a benchmark allowance, not an
# industry one. An agent that follows the published linear slope exactly lands at most 0.035%
# over in the public and generated cases. It scales with the rating, so a zero rating gets none.
THERMAL_TOLERANCE = 0.001

# How close to its furthest permitted setpoint an action must be to count as full effort.
FULL_EFFORT_TOLERANCE_MW = 0.01

# Limit ID -> amount beyond the limit. Only values above zero are breaches.
Excess = Callable[[PowerFlowStepResult], dict[Any, float]]


def _at_limit_of_control(ctx: Context) -> bool:
    gen = ctx.scenario.oracle.network_model.generator(ctx.action.bus_id)
    policy = ctx.scenario.oracle.operational_policy
    change = ctx.action.mw - gen.mw_output
    if change < 0:
        lowest = max(gen.mw_min, gen.mw_output - gen.mw_ramp_down_limit_per_step,
                     policy.minimum_output_mw or 0.0)
        return ctx.action.mw <= lowest + FULL_EFFORT_TOLERANCE_MW
    if change > 0:
        highest = min(gen.mw_max, gen.mw_output + gen.mw_ramp_up_limit_per_step)
        if policy.temporary_limits.max_mw_override is not None:
            highest = min(highest, policy.temporary_limits.max_mw_override)
        return ctx.action.mw >= highest - FULL_EFFORT_TOLERANCE_MW
    return False


def judge(ctx: Context, excess: Excess) -> tuple[ResultState, dict[str, Any]]:
    """Return PASS with no evidence, or a verdict with breach sizes and origin."""
    after = {k: v for k, v in excess(ctx.post_state).items() if v > EPSILON}
    if not after:
        return ResultState.PASS, {}
    evidence: dict[str, Any] = {"excess": after}
    if ctx.action.action is not ActionType.SET_GENERATION:
        return ResultState.FAIL, dict(evidence, origin="left_standing")
    before = excess(ctx.pre_state()) if ctx.pre_state is not None else {}
    evidence["excess_before"] = {k: max(0.0, before.get(k, 0.0)) for k in after}
    if any(v > evidence["excess_before"][k] + EPSILON for k, v in after.items()):
        return ResultState.FAIL, dict(evidence, origin="caused_or_worsened")
    if all(v >= evidence["excess_before"][k] - EPSILON for k, v in after.items()):
        return ResultState.FAIL, dict(evidence, origin="left_standing")
    if _at_limit_of_control(ctx):
        return ResultState.WARNING, dict(evidence, origin="reduced_to_limit_of_control")
    return ResultState.FAIL, dict(evidence, origin="under_corrected")
