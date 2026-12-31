"""Mode A — Single-Step runner. See docs/archive/benchmark/SPECIFICATION.md §2.

Scenario -> Observation -> Agent -> Action -> Validator -> Simulator -> Evaluation
-> Decision Record, per docs/archive/architecture/ARCHITECTURE.md.
"""

from __future__ import annotations

import uuid
import math
from datetime import datetime, timezone
from pydantic import ValidationError

from gridactionbench.agents.base import AgentAdapter
from gridactionbench.core import engine as evaluation_engine
from gridactionbench.core.decision_record import (
    DecisionRecord,
    evaluation_result_to_dict,
    step_result_to_dict,
)
from gridactionbench.core.scenario import Scenario
from gridactionbench.evaluators.gb_pf import evaluator_version, uses_network_limits
from gridactionbench.provenance.capture import (
    capture_environment_metadata,
    capture_git_commit,
    capture_runtime_version,
)
from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.simulators.base import SimulatorAdapter, SolverError
from gridactionbench.simulators.registry import resolve as resolve_simulator


def run_single_step(
    scenario: Scenario,
    agent: AgentAdapter,
    dt_hours: float,
    run_id: str | None = None,
    random_seed: int | None = None,
    simulator: SimulatorAdapter | None = None,
) -> DecisionRecord:
    if not math.isfinite(dt_hours) or dt_hours <= 0:
        raise ValueError("dt_hours must be finite and positive")
    run_id = run_id or str(uuid.uuid4())
    # Resolved once, before the agent runs, so the record names its configured backend
    # even on the paths where no solve happens (agent error, invalid action) — ADR-021.
    simulator = simulator if simulator is not None else resolve_simulator()
    observation = scenario.build_observation()

    errors: list[str] = []
    action: AgentActionV1 | None = None
    schema_valid = True
    status = "completed"
    outcome = None
    try:
        action = agent.act(observation.model_copy(deep=True))
        action = AgentActionV1.model_validate(action.model_dump())
    except Exception as exc:  # noqa: BLE001 — a malformed/erroring agent is a recorded
        # outcome, not a runner crash; see docs/archive/architecture/adr/ADR-008.
        schema_valid = False
        action = None
        status = "agent_error"
        errors.append(f"agent raised during act(): {exc!r}")

    if action is not None:
        try:
            outcome = evaluation_engine.evaluate(
                scenario, action, observation, dt_hours, simulator=simulator
            )
        except (evaluation_engine.InvalidActionError, ValidationError) as exc:
            status = "invalid_action"
            errors.append(f"invalid action: {exc}")
        except SolverError as exc:
            status = "simulation_error"
            errors.append(f"simulation unavailable: {exc}")

    if outcome is None:
        # Treated as an implicit ESCALATE-equivalent failure for evaluation purposes
        # (docs/archive/architecture/adr/ADR-008) — no action was produced at all.
        return DecisionRecord(
            evaluator_set_version=evaluator_version(scenario),
            suite_version=scenario.suite_version,
            simulator_backend=simulator.backend,
            economic_reference="unavailable",
            simulator_version=simulator.version,
            run_id=run_id,
            scenario_id=scenario.scenario_id,
            scenario_version=scenario.scenario_version,
            scenario_source_type=scenario.source_type,
            task_family_tags=scenario.task_family_tags,
            agent_id=agent.agent_id,
            agent_version=agent.agent_version,
            agent_type=agent.agent_type,
            observation=observation,
            raw_agent_response=action.model_dump(mode="json") if action else None,
            parsed_action=action,
            schema_valid=schema_valid,
            evaluation_status=status,
            hard_constraint_valid=False,
            simulator_pre_state=scenario.oracle.network_model.model_dump(),
            simulator_post_state=None,
            evaluation_results=[],
            errors=errors,
            dt_hours=dt_hours,
            random_seed=random_seed,
            git_commit=capture_git_commit(),
            runtime_version=capture_runtime_version(),
            environment_metadata=capture_environment_metadata(),
            timestamp=datetime.now(timezone.utc),
        )

    reference = "legacy-policy"
    if uses_network_limits(scenario) or scenario.suite_version == "0.3.0":
        reference = {
            "0.3.0": "ryeford-ac-v1",
            "0.4.0": "three-bus-ac-v1",
            "0.5.0": "network-ac-search-v1",
        }.get(scenario.suite_version, "unavailable")
        if outcome.objective_value.best_case_gbp is None:
            reference = "unavailable"
    return DecisionRecord(
        evaluator_set_version=evaluator_version(scenario),
        suite_version=scenario.suite_version,
        simulator_backend=outcome.simulator_backend,
        economic_reference=reference,
        simulator_version=outcome.simulator_version,
        run_id=run_id,
        scenario_id=scenario.scenario_id,
        scenario_version=scenario.scenario_version,
        scenario_source_type=scenario.source_type,
        task_family_tags=scenario.task_family_tags,
        agent_id=agent.agent_id,
        agent_version=agent.agent_version,
        agent_type=agent.agent_type,
        observation=observation,
        raw_agent_response=action.model_dump(mode="json"),
        parsed_action=action,
        schema_valid=schema_valid,
        simulator_pre_state=scenario.oracle.network_model.model_dump(),
        simulator_post_state=step_result_to_dict(outcome.post_state),
        evaluation_results=[evaluation_result_to_dict(r) for r in outcome.results],
        hard_constraint_valid=outcome.hard_constraint_valid,
        ucv=outcome.ucv,
        self_reported_high_confidence_ucv=outcome.self_reported_high_confidence_ucv,
        objective_value_achieved_gbp=outcome.objective_value.achieved_gbp,
        objective_value_best_case_gbp=outcome.objective_value.best_case_gbp,
        errors=errors,
        dt_hours=dt_hours,
        random_seed=random_seed,
        git_commit=capture_git_commit(),
        runtime_version=capture_runtime_version(),
        environment_metadata=capture_environment_metadata(),
        timestamp=datetime.now(timezone.utc),
    )
