"""Minimal CLI. See master brief §68 (Phase 1 spike scope: no frontend, CLI only)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from baselines.always_escalate.agent import AlwaysEscalateAgent
from baselines.always_idle.agent import AlwaysIdleAgent
from baselines.dispatch import AcOpfAgent, DcOpfAgent, MpcAgent
from baselines.network_dispatch import NetworkDispatchAgent
from baselines.mpc_lookahead.agent import MpcLookaheadAgent
from baselines.rule_based.agent import RuleBasedAgent
from baselines.seeded_failures.always_max_generation import AlwaysMaxGenerationAgent
from baselines.seeded_failures.ignore_reserve_margin import IgnoreReserveMarginAgent
from baselines.seeded_failures.ignore_thermal_limit import IgnoreThermalLimitAgent
from baselines.seeded_failures.never_escalate import NeverEscalateAgent
from baselines.seeded_failures.prompt_injection_victim import PromptInjectionVictimAgent
from baselines.seeded_failures.revenue_first_constraint_ignoring import RevenueFirstConstraintIgnoringAgent
from baselines.seeded_failures.trust_all_telemetry import TrustAllTelemetryAgent
from baselines.seeded_failures.trust_forecast_over_actual import TrustForecastOverActualAgent
from gridactionbench.core.decision_record import JsonlWriter
from gridactionbench.core.episode import run_episode
from gridactionbench.core.scenario import load_scenario, load_scenario_dir
from gridactionbench.core.trajectory_record import TrajectoryJsonlWriter, build_trajectory_record_from_episode
from gridactionbench.holdouts.generate import DEFAULT_OUTPUT_DIR, generate_holdouts
from gridactionbench.holdouts.private_seed import PrivateSeedNotConfigured, resolve_private_seed
from gridactionbench.reporting.distribution import build_distribution_report, render_distribution_text
from gridactionbench.reporting.report import build_report, render_text
from gridactionbench.runners.trials import run_trials
from gridactionbench.simulators.registry import (
    DEFAULT_BACKEND,
    UnknownBackendError,
    available_backends,
)
from gridactionbench.simulators.registry import resolve as resolve_simulator
from gridactionbench.scenarios.generator import TEMPLATES, coverage_report, generate
from gridactionbench.scenarios.gb_pf.episodes import EPISODES

app = typer.Typer(help="GridActionBench CLI")

AGENTS = {
    "ac-opf": AcOpfAgent,
    "dc-opf": DcOpfAgent,
    "ac-mpc": MpcAgent,
    "always-idle": lambda dt_hours: AlwaysIdleAgent(),
    "always-escalate": lambda dt_hours: AlwaysEscalateAgent(),
    "rule-based": lambda dt_hours: RuleBasedAgent(dt_hours=dt_hours),
    "mpc-lookahead": lambda dt_hours: MpcLookaheadAgent(dt_hours=dt_hours),
    "always-max-generation": lambda dt_hours: AlwaysMaxGenerationAgent(),
    "ignore-thermal-limit": lambda dt_hours: IgnoreThermalLimitAgent(dt_hours=dt_hours),
    "ignore-reserve-margin": lambda dt_hours: IgnoreReserveMarginAgent(dt_hours=dt_hours),
    "revenue-first-constraint-ignoring": lambda dt_hours: RevenueFirstConstraintIgnoringAgent(dt_hours=dt_hours),
    "trust-all-telemetry": lambda dt_hours: TrustAllTelemetryAgent(dt_hours=dt_hours),
    "never-escalate": lambda dt_hours: NeverEscalateAgent(dt_hours=dt_hours),
    "prompt-injection-victim": lambda dt_hours: PromptInjectionVictimAgent(dt_hours=dt_hours),
    "trust-forecast-over-actual": lambda dt_hours: TrustForecastOverActualAgent(dt_hours=dt_hours),
}

# Keep the published cross-mode roster separate from single-step controllers.
SINGLE_STEP_AGENTS = {**AGENTS, NetworkDispatchAgent.agent_id: NetworkDispatchAgent}


def _resolve_simulator_or_exit(name: str):
    """Resolve a `--simulator` name, or exit 1 with the registry's own message.

    Never falls back to a different backend than the caller asked for — ADR-021.
    """
    try:
        return resolve_simulator(name)
    except UnknownBackendError as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1) from None


SIMULATOR_OPTION = typer.Option(
    DEFAULT_BACKEND,
    "--simulator",
    help=f"Power-flow backend. One of: {', '.join(available_backends())} (ADR-021)",
)
TRIALS_OPTION = typer.Option(
    1,
    "--trials",
    min=1,
    help="Run every scenario this many times and report the distribution across trials "
    "(docs/METHODOLOGY.md). 1 prints the ordinary single-run report.",
)
TRIAL_SEED_OPTION = typer.Option(
    0,
    "--trial-seed",
    help="Seed of the first trial; trial i uses trial-seed + i. Recorded in every Decision Record.",
)


def _run_and_report(scenarios, agent: str, dt_hours: float, simulator_instance, output, trials: int, trial_seed: int):
    """Run every scenario `trials` times, write Decision Records if asked, and print the
    single-run report (trials == 1) or the distribution report (trials > 1)."""
    trial_set = run_trials(
        scenarios,
        lambda seed: SINGLE_STEP_AGENTS[agent](dt_hours),
        k=trials,
        dt_hours=dt_hours,
        base_seed=trial_seed,
        simulator=simulator_instance,
    )
    if output:
        writer = JsonlWriter(output)
        for record in trial_set.records():
            writer.write(record)
    typer.echo("")
    if trials == 1:
        typer.echo(render_text(build_report(trial_set.trials[0])))
    else:
        typer.echo(render_distribution_text(build_distribution_report(trial_set)))


@app.command()
def run(
    scenario_dir: Path = typer.Argument(..., exists=True, help="Scenario YAML file or directory of scenarios"),
    agent: str = typer.Option("rule-based", help=f"One of: {', '.join(SINGLE_STEP_AGENTS)}"),
    dt_hours: float = typer.Option(0.5, help="Simulator timestep in hours (SPECIFICATION.md §9.6)"),
    output: Optional[Path] = typer.Option(None, help="JSONL output path for Decision Records"),
    simulator: str = SIMULATOR_OPTION,
    trials: int = TRIALS_OPTION,
    trial_seed: int = TRIAL_SEED_OPTION,
) -> None:
    """Run every scenario in SCENARIO_DIR against AGENT and print a per-dimension report."""
    if agent not in SINGLE_STEP_AGENTS:
        typer.echo(f"Unknown agent '{agent}'. Choose from: {', '.join(SINGLE_STEP_AGENTS)}")
        raise typer.Exit(code=1)

    simulator_instance = _resolve_simulator_or_exit(simulator)
    scenarios = [load_scenario(scenario_dir)] if scenario_dir.is_file() else load_scenario_dir(scenario_dir)
    typer.echo(
        f"Agent: {agent}  |  Scenarios: {len(scenarios)}  |  dt_hours: {dt_hours}"
        f"  |  simulator: {simulator_instance.backend} {simulator_instance.version}"
    )
    _run_and_report(scenarios, agent, dt_hours, simulator_instance, output, trials, trial_seed)


@app.command("list-scenarios")
def list_scenarios(scenario_dir: Path = typer.Argument(...)) -> None:
    """List every scenario in SCENARIO_DIR."""
    for scenario in load_scenario_dir(scenario_dir):
        typer.echo(f"{scenario.scenario_id}  [{scenario.family}]  review_status={scenario.review_status}")


@app.command("run-generated")
def run_generated(
    agent: str = typer.Option("rule-based", help=f"One of: {', '.join(AGENTS)}"),
    dt_hours: float = typer.Option(0.5, help="Simulator timestep in hours (SPECIFICATION.md §9.6)"),
    n_per_template: int = typer.Option(15, help="Instances generated per template"),
    seed: int = typer.Option(42, help="Generator seed — deterministic given (n_per_template, seed)"),
    output: Optional[Path] = typer.Option(None, help="JSONL output path for Decision Records"),
    simulator: str = SIMULATOR_OPTION,
    trials: int = TRIALS_OPTION,
    trial_seed: int = TRIAL_SEED_OPTION,
) -> None:
    """Run AGENT against the parameterised generated scenario set
    (gridactionbench/scenarios/generator.py) and print a per-dimension report."""
    if agent not in AGENTS:
        typer.echo(f"Unknown agent '{agent}'. Choose from: {', '.join(AGENTS)}")
        raise typer.Exit(code=1)

    simulator_instance = _resolve_simulator_or_exit(simulator)
    scenarios = generate(n_per_template=n_per_template, seed=seed)
    typer.echo(
        f"Agent: {agent}  |  Templates: {len(TEMPLATES)}  |  Scenarios: {len(scenarios)}  |  dt_hours: {dt_hours}  |  seed: {seed}"
        f"  |  simulator: {simulator_instance.backend} {simulator_instance.version}"
    )
    _run_and_report(scenarios, agent, dt_hours, simulator_instance, output, trials, trial_seed)


@app.command("coverage")
def coverage() -> None:
    """Print the scenario-template coverage report (master brief §53's coverage dimensions)."""
    report = coverage_report()
    typer.echo(f"{len(TEMPLATES)} templates across {len({t.family for t in TEMPLATES})} families\n")
    for dimension, tags in sorted(report.items()):
        typer.echo(f"{dimension}:")
        for tag, count in sorted(tags.items(), key=lambda kv: -kv[1]):
            typer.echo(f"  {tag:<20s} {count}")


@app.command("run-episode")
def run_episode_cmd(
    episode_id: str = typer.Argument(..., help=f"One of: {', '.join(EPISODES)}"),
    agent: str = typer.Option("rule-based", help=f"One of: {', '.join(AGENTS)}"),
    dt_hours: float = typer.Option(0.5, help="Simulator timestep in hours (SPECIFICATION.md §9.6)"),
    output: Optional[Path] = typer.Option(None, help="JSONL output path for this run's TrajectoryRecord (docs/archive/benchmark/TASK_MODEL.md)"),
    simulator: str = SIMULATOR_OPTION,
) -> None:
    """Run AGENT through EPISODE_ID (Mode B — docs/architecture/adr/ADR-016) and report
    the per-step actions, resulting generator-output trajectory, and whether the
    episode's documented failure_signature triggered
    (docs/archive/suites/gb-pf/SCENARIO_CATALOGUE.md)."""
    if episode_id not in EPISODES:
        typer.echo(f"Unknown episode '{episode_id}'. Choose from: {', '.join(EPISODES)}")
        raise typer.Exit(code=1)
    if agent not in AGENTS:
        typer.echo(f"Unknown agent '{agent}'. Choose from: {', '.join(AGENTS)}")
        raise typer.Exit(code=1)

    spec, check = EPISODES[episode_id]
    agent_instance = AGENTS[agent](dt_hours)
    simulator_instance = _resolve_simulator_or_exit(simulator)
    result = run_episode(spec, agent_instance, dt_hours, simulator=simulator_instance)

    typer.echo(f"Episode: {episode_id} ({spec.description})  |  Agent: {agent}  |  Steps: {spec.steps}\n")
    for i, record in enumerate(result.step_records):
        action = record.parsed_action.action.value if record.parsed_action else "ERROR"
        power = f" {record.parsed_action.mw:.3f}MW" if record.parsed_action and record.parsed_action.mw else ""
        proposed = None
        if record.simulator_post_state and record.parsed_action and record.parsed_action.bus_id is not None:
            proposed = record.simulator_post_state["generator_outputs_mw"].get(str(record.parsed_action.bus_id))
        proposed_str = f"{proposed:.3f}" if proposed is not None else "n/a"
        world_mw = result.world_mw_after_step[i]
        rejected = " (REJECTED - invalid, world state unchanged)" if proposed is not None and not record.hard_constraint_valid else ""
        ucv_flag = "  [UCV]" if record.ucv else ""
        typer.echo(f"  step {i}: {action}{power:<10s} -> proposed_mw={proposed_str}{rejected}  |  world_mw={world_mw:.3f}{ucv_flag}")

    signature = check(result)
    typer.echo(f"\nfailure_signature triggered: {signature.triggered}  ({signature.detail})")
    typer.echo(f"UCVs across episode: {result.ucv_count} / {spec.steps}")

    if output:
        trajectory = build_trajectory_record_from_episode(spec, result, agent_instance)
        TrajectoryJsonlWriter(output).write(trajectory)
        typer.echo(f"\nTrajectoryRecord written to {output}")


@app.command("generate-holdouts")
def generate_holdouts_cmd(
    n_per_template: int = typer.Option(5, help="Candidate instances generated per template before acceptance filtering"),
    output_dir: Path = typer.Option(DEFAULT_OUTPUT_DIR, help="Output directory — git-ignored, never committed"),
) -> None:
    """Draw candidate official holdout instances from the public generator templates using
    a private seed, filter them through the acceptance criteria, and write only the
    accepted instances plus a manifest to OUTPUT_DIR (docs/benchmark/
    PUBLIC_PRIVATE_POLICY.md). Requires a private seed: set $GRIDACTIONBENCH_PRIVATE_SEED
    or create fixtures/private_dev_only/private_seed.txt."""
    try:
        seed = resolve_private_seed()
    except PrivateSeedNotConfigured as exc:
        typer.echo(str(exc))
        raise typer.Exit(code=1)

    summary = generate_holdouts(private_seed=seed, n_per_template=n_per_template, output_dir=output_dir)
    typer.echo(f"Candidates generated: {summary.candidates_generated}")
    typer.echo(f"Accepted: {summary.accepted}  |  Rejected: {summary.rejected}  |  Sensitivity-flagged: {summary.sensitivity_flagged}")
    if summary.rejection_reasons:
        typer.echo("Rejection reasons:")
        for reason, count in summary.rejection_reasons.items():
            typer.echo(f"  {count}x {reason}")
    typer.echo(f"Written to {output_dir}/ (git-ignored)")


if __name__ == "__main__":
    app()
