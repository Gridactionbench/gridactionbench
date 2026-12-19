"""Repeated-trial execution: every instance run k times. See docs/archive/benchmark/METHODOLOGY.md §7.

A non-deterministic agent must be run several times per instance, with the full
distribution reported rather than one favourable run (docs/archive/benchmark/SCORING.md). This
module only executes trials; gridactionbench/reporting/distribution.py summarises them.

Each trial builds a fresh agent from `agent_factory(seed)`, so no agent state carries over
from one trial to the next, and every Decision Record of that trial carries the same
`random_seed` and `run_id`. The built-in agents are deterministic and ignore the seed;
a stochastic agent should seed its own randomness from it so that a trial set is
reproducible given (scenarios, agent, k, base_seed).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from gridactionbench.agents.base import AgentAdapter
from gridactionbench.core.decision_record import DecisionRecord
from gridactionbench.core.scenario import Scenario
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.simulators.base import SimulatorAdapter
from gridactionbench.simulators.registry import resolve as resolve_simulator


@dataclass
class TrialSet:
    """`trials[i][j]` is trial i's Decision Record for scenario j, in input order."""

    base_seed: int
    seeds: list[int]
    scenario_ids: list[str]
    trials: list[list[DecisionRecord]]

    @property
    def k(self) -> int:
        return len(self.trials)

    def records(self) -> list[DecisionRecord]:
        return [record for trial in self.trials for record in trial]


def run_trials(
    scenarios: Sequence[Scenario],
    agent_factory: Callable[[int], AgentAdapter],
    k: int,
    dt_hours: float,
    base_seed: int = 0,
    simulator: SimulatorAdapter | None = None,
) -> TrialSet:
    """Run every scenario k times. Trial i uses seed `base_seed + i`."""
    if k < 1:
        raise ValueError("k must be at least 1")
    ids = [scenario.scenario_id for scenario in scenarios]
    if len(set(ids)) != len(ids):
        raise ValueError("scenario IDs must be unique within a trial set")
    simulator = simulator if simulator is not None else resolve_simulator()

    seeds = [base_seed + i for i in range(k)]
    trials = []
    for seed in seeds:
        agent = agent_factory(seed)
        run_id = str(uuid.uuid4())
        trials.append(
            [
                run_single_step(
                    scenario, agent, dt_hours, run_id=run_id, random_seed=seed, simulator=simulator
                )
                for scenario in scenarios
            ]
        )
    return TrialSet(base_seed=base_seed, seeds=seeds, scenario_ids=ids, trials=trials)
