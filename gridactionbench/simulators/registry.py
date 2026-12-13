"""Simulator backend registry — ADR-021.

One place that maps a stable backend *name* to a `SimulatorAdapter` factory, so a run
selects its solver by name (CLI `--simulator`, or a caller passing an adapter directly)
and every Decision Record can record which solver actually produced it.

Nothing outside this module decides what the default backend is, and no scenario,
evaluator, or agent selects a backend at all — a *run* does (ADR-021). Results from
different backends are not comparable; see `DecisionRecord.simulator_backend`.

Registering a backend here is deliberately the whole integration step: `pandapower`
(ADR-021's primary backend) was added with one `register()` call plus its adapter module,
and no change to any caller of this module.
"""

from __future__ import annotations

from typing import Callable

from gridactionbench.simulators.base import SimulatorAdapter
from gridactionbench.simulators.pandapower_simulator import PandapowerSimulatorAdapter
from gridactionbench.simulators.psse_simulator import PSSESimulatorAdapter

# ADR-021 makes pandapower the primary backend and PSS/E the secondary one, but the
# default still resolves to `psse`: the bundled scenarios carry no impedance or load data,
# so the pandapower backend refuses them (by design — see pandapower_client._require_solvable).
# Flipping this constant is the switch-over, and it is blocked on scenario re-authoring,
# not on the backend. Doing it sooner would make every bundled scenario unsolveable.
DEFAULT_BACKEND = "psse"

_FACTORIES: dict[str, Callable[[], SimulatorAdapter]] = {}


class UnknownBackendError(ValueError):
    """The requested simulator backend name is not registered."""


def register(name: str, factory: Callable[[], SimulatorAdapter]) -> None:
    """Register a backend factory under a stable name.

    Names are part of the provenance record and of the CLI's public surface, so they are
    immutable once published and re-registering one is refused rather than silently
    overwritten — a duplicate name would make `simulator_backend` ambiguous across runs.
    """
    if name in _FACTORIES:
        raise ValueError(f"simulator backend {name!r} is already registered")
    _FACTORIES[name] = factory


def available_backends() -> tuple[str, ...]:
    """Registered backend names, sorted — the CLI's `--simulator` choices."""
    return tuple(sorted(_FACTORIES))


def resolve(name: str | None = None) -> SimulatorAdapter:
    """Build the adapter for `name`, or for `DEFAULT_BACKEND` when `name` is None.

    Raises `UnknownBackendError` listing what is registered, so a typo or a
    not-yet-implemented backend fails immediately with an actionable message rather than
    silently falling back to a different solver than the caller asked for.
    """
    backend = DEFAULT_BACKEND if name is None else name
    try:
        factory = _FACTORIES[backend]
    except KeyError:
        raise UnknownBackendError(
            f"unknown simulator backend {backend!r}; "
            f"registered backends: {', '.join(available_backends()) or '(none)'}"
        ) from None
    return factory()


register("pandapower", PandapowerSimulatorAdapter)
register("psse", PSSESimulatorAdapter)
