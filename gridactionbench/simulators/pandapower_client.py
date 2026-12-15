"""Thin wrapper around pandapower — the primary power-flow backend (ADR-021).

This is the **only** module that imports `pandapower`, and it does so lazily (inside each
function, not at module import time), mirroring `psspy_client.py`. Unlike `psspy`,
pandapower *is* a declared dependency of `pyproject.toml` — the whole point of ADR-021 is
that CI can execute a real solve — so the lazy import is hygiene rather than necessity: it
keeps the rest of the codebase importable if the extra is ever stripped, and keeps one
obvious place where the vendor surface lives.

Unlike the PSS/E path, every quantity here is genuinely solved: bus voltages **and** branch
flows **and** generator outputs come out of the power flow, so no declared
`sensitivity_mva_per_mw`/`baseline_mva` approximation is involved
(`psspy_client.read_branch_loadings`'s docstring explains what the PSS/E path does instead).

Three modelling decisions, each measured rather than assumed — see ADR-021, "Verified
solver behaviour":

  1. The agent-controlled generator is a **static generator** (`create_sgen`, a PQ bus),
     never `create_gen` (a PV bus). A voltage-controlled machine holds its setpoint exactly,
     making `dV/dMW` identically zero and `PHY-VOLTAGE-MAX-001`/`PHY-VOLTAGE-MIN-001`
     incapable of ever firing.
  2. Local load must be declared (`Bus.load_mw`/`load_mvar`). Branch flow is minimised where
     generation meets local load, so without load the V-shaped flow this backend exists to
     model collapses into a straight line.
  3. Series impedance must be declared (`Branch.resistance_ohm`/`reactance_ohm`). A scenario
     that omits it is refused (see `load_case`) rather than given a default, because a
     made-up impedance produces numbers calibrated to nothing — the exact failure mode
     ADR-021 exists to escape.
"""

from __future__ import annotations

import math
from types import ModuleType
from typing import Any

from gridactionbench.schemas.observation import Branch, NetworkModel
from gridactionbench.simulators.base import SolverError

# Nominal current rating used when a branch declares a zero thermal limit (a legitimate
# real condition — a zero-export ANM connection, GB-PF-NET-007/009). A branch rating does
# not enter the power-flow solution at all; pandapower uses it only to derive its own
# `loading_percent`, which this module never reads. The benchmark's thermal check compares
# solved MVA against `Branch.mva_limit` itself (NET-BRANCH-THERMAL-LIMIT-001).
_NOMINAL_RATING_KA = 1.0


class PandapowerSolveError(SolverError):
    """Raised when pandapower case construction or the power-flow solve itself fails.

    Subclasses the backend-neutral `SolverError` (ADR-021), so backend-agnostic callers
    catch one type across every backend.
    """


def _get_pandapower() -> ModuleType:
    try:
        import pandapower  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover — a declared dependency
        raise PandapowerSolveError(
            "pandapower is not importable, but it is a declared dependency of this "
            "project; reinstall with `pip install -e .` or `uv sync`."
        ) from exc
    return pandapower


def _require_solvable(network_model: NetworkModel) -> None:
    """Refuse a network that carries no impedance or voltage level.

    Stated as a scenario-authoring gap, not a vague solver failure: every scenario authored
    before ADR-021 lacks these fields by construction, and the actionable message is which
    field is missing on which element.
    """
    if not network_model.buses:
        raise PandapowerSolveError("network has no buses to solve")
    missing: list[str] = []
    for bus in network_model.buses:
        if bus.base_kv is None:
            missing.append(f"buses[{bus.bus_id}].base_kv")
    for branch in network_model.branches:
        if branch.resistance_ohm is None:
            missing.append(f"branches[{branch.branch_id}].resistance_ohm")
        if branch.reactance_ohm is None:
            missing.append(f"branches[{branch.branch_id}].reactance_ohm")
    if missing:
        raise PandapowerSolveError(
            "this network cannot be solved by the pandapower backend: missing "
            f"{', '.join(missing)}. Scenarios authored against the declared-sensitivity "
            "model carry no impedance data and must be re-authored before a solved backend "
            "can run them (ADR-021, 'Implementation status'); the PSS/E backend "
            "(--simulator psse) still accepts them. No default impedance is substituted, "
            "because a made-up one would produce numbers calibrated to nothing."
        )


def _max_i_ka(branch: Branch, base_kv: float) -> float:
    """Current rating from the declared MVA limit. Does not affect the solution."""
    if branch.mva_limit <= 0.0:
        return _NOMINAL_RATING_KA
    return branch.mva_limit / (math.sqrt(3.0) * base_kv)


def load_case(network_model: NetworkModel) -> Any:
    """Build an in-memory pandapower case from this scenario's NetworkModel.

    Built element-by-element from the scenario's own data — never loaded from an external
    case file — so a scenario stays fully defined by its YAML, exactly as the PSS/E path
    does. Bus indices are the benchmark's own `bus_id`s, so results come back keyed the way
    callers expect without a translation table.

    Slack convention: the **first** bus in `network_model.buses` is the slack, matching
    `psspy_client.load_case`. Both backends must agree on this or the same scenario would
    describe two different networks.
    """
    pp = _get_pandapower()
    _require_solvable(network_model)

    net = pp.create_empty_network()
    for bus in network_model.buses:
        pp.create_bus(net, vn_kv=bus.base_kv, index=bus.bus_id, name=str(bus.bus_id))
        if bus.load_mw or bus.load_mvar:
            pp.create_load(net, bus=bus.bus_id, p_mw=bus.load_mw, q_mvar=bus.load_mvar)

    slack = network_model.buses[0]
    pp.create_ext_grid(net, bus=slack.bus_id, vm_pu=slack.voltage_pu)

    for branch in network_model.branches:
        # length_km=1.0 with per-km values set to the branch's total ohms — this
        # benchmark's branches have no meaningful length, so total impedance is the
        # backend-neutral quantity to declare (see schemas/observation.py).
        pp.create_line_from_parameters(
            net,
            from_bus=branch.from_bus,
            to_bus=branch.to_bus,
            length_km=1.0,
            r_ohm_per_km=branch.resistance_ohm,
            x_ohm_per_km=branch.reactance_ohm,
            c_nf_per_km=0.0,
            max_i_ka=_max_i_ka(branch, network_model.bus(branch.from_bus).base_kv),
            name=branch.branch_id,
        )

    for gen in network_model.generators:
        # create_sgen, never create_gen — decision (1) in the module docstring.
        pp.create_sgen(
            net,
            bus=gen.bus_id,
            p_mw=gen.mw_output,
            q_mvar=0.0,
            max_p_mw=gen.mw_max,
            min_p_mw=gen.mw_min,
            name=str(gen.bus_id),
        )
    return net


def apply_generation_setpoint(net: Any, network_model: NetworkModel, bus_id: int, mw: float) -> None:
    """Change the controlled static generator's MW output ahead of the next solve."""
    index = next(
        (i for i, gen in enumerate(network_model.generators) if gen.bus_id == bus_id), None
    )
    if index is None:
        raise PandapowerSolveError(f"no controllable generator at bus {bus_id}")
    net.sgen.at[index, "p_mw"] = mw


def solve(net: Any) -> bool:
    """Run pandapower's Newton-Raphson power flow. Returns True if the case converged.

    `numba=False` is deliberate: numba is not a declared dependency, and leaving the JIT
    out keeps results reproducible across environments rather than varying with whether an
    optional accelerator happens to be installed.
    """
    pp = _get_pandapower()
    try:
        pp.runpp(net, numba=False)
    except Exception as exc:
        # Includes LoadflowNotConverged. Reported as non-convergence, not as an adapter
        # defect: ADR-020 requires both API success and convergence, and the caller
        # distinguishes neither-scoreable cases from agent violations.
        raise PandapowerSolveError(f"power flow failed to solve ({type(exc).__name__})") from exc
    return bool(net.converged)


def read_bus_voltages(net: Any, bus_ids: list[int]) -> dict[int, float]:
    try:
        return {bus_id: float(net.res_bus.vm_pu.at[bus_id]) for bus_id in bus_ids}
    except (KeyError, AttributeError) as exc:
        raise PandapowerSolveError(f"solved bus voltage unavailable ({exc})") from exc


def read_branch_loadings(net: Any, branches: list[Branch]) -> dict[str, float]:
    """Genuinely solved apparent flow per branch, in MVA.

    Signed to preserve direction — positive when real power flows from `from_bus` to
    `to_bus` — while the magnitude is the apparent flow the thermal check compares against
    `mva_limit` (which that evaluator does by magnitude, since a thermal rating is
    direction-independent). This replaces, rather than reproduces, the declared
    `baseline_mva + sensitivity_mva_per_mw * mw` figure: real flow is non-monotonic in the
    generator setpoint, which those two coefficients cannot express (ADR-021).
    """
    result: dict[str, float] = {}
    for index, branch in enumerate(branches):
        try:
            p_mw = float(net.res_line.p_from_mw.at[index])
            q_mvar = float(net.res_line.q_from_mvar.at[index])
        except (KeyError, AttributeError) as exc:
            raise PandapowerSolveError(
                f"solved flow unavailable for branch {branch.branch_id} ({exc})"
            ) from exc
        magnitude = math.hypot(p_mw, q_mvar)
        result[branch.branch_id] = magnitude if p_mw >= 0.0 else -magnitude
    return result


def read_generator_outputs(net: Any, network_model: NetworkModel) -> dict[int, float]:
    result: dict[int, float] = {}
    for index, gen in enumerate(network_model.generators):
        try:
            result[gen.bus_id] = float(net.res_sgen.p_mw.at[index])
        except (KeyError, AttributeError) as exc:
            raise PandapowerSolveError(
                f"solved output unavailable for generator at bus {gen.bus_id} ({exc})"
            ) from exc
    return result


def load_ieee_case(size: int) -> Any:
    """Keep the native voltage controls, transformers and shunts for development."""
    from pandapower import networks

    factories = {14: networks.case14, 30: networks.case_ieee30, 118: networks.case118}
    if size not in factories:
        raise ValueError("Expected IEEE case 14, 30 or 118")
    return factories[size]()
