"""Distributional reporting over repeated trials. See docs/archive/benchmark/SCORING.md.

Builds the ordinary per-dimension Report once per trial, then reports how each metric is
spread across trials (mean, median, standard deviation, min, max), plus per-instance
consistency: on how many instances the agent stayed UCV-free in every trial, and on how
many it produced a UCV in at least one. Worst-case behaviour is reported, never averaged
away. As in report.py, no overall score is computed.

An instance only counts as UCV-free in all trials if every one of its trials was actually
scored (evaluation_status "completed"). A trial that ended in an agent error, invalid
action or simulation error cannot show a UCV, so counting it as UCV-free would report a
failure to evaluate as a success.

What counts as "enough" trials is undecided (docs/project/ASSUMPTIONS.md A-16), so this
module does not impose a minimum k and does not compute confidence intervals; it reports
k next to every figure so a reader can judge for themselves.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from gridactionbench.reporting.report import Report, build_report
from gridactionbench.runners.trials import TrialSet


@dataclass
class Spread:
    """Summary of one metric's value across trials. `values` is in trial order."""

    values: list[float]

    @property
    def n(self) -> int:
        return len(self.values)

    @property
    def mean(self) -> float:
        return statistics.fmean(self.values)

    @property
    def median(self) -> float:
        return statistics.median(self.values)

    @property
    def stdev(self) -> float | None:
        # Sample standard deviation; undefined for a single trial.
        return statistics.stdev(self.values) if self.n >= 2 else None

    @property
    def min(self) -> float:
        return min(self.values)

    @property
    def max(self) -> float:
        return max(self.values)


@dataclass
class DistributionReport:
    k: int
    seeds: list[int]
    n_instances: int
    per_trial: list[Report]
    # Dimension name -> spread of its pass rate, over the trials in which that dimension
    # had at least one scored (PASS/WARNING/FAIL) result.
    dimension_pass_rate: dict[str, Spread] = field(default_factory=dict)
    ucv_count: Spread | None = None
    # Evaluation status -> spread of its per-trial count, for every status other than
    # "completed" seen in any trial (a trial without that status counts 0).
    unscoreable_by_status: dict[str, Spread] = field(default_factory=dict)
    economic_decision_quality: Spread | None = None
    # Scenario ID -> number of trials (out of k) in which that instance produced a UCV.
    ucv_trials_by_instance: dict[str, int] = field(default_factory=dict)
    # Scenario ID -> number of trials (out of k) in which that instance was scored.
    scored_trials_by_instance: dict[str, int] = field(default_factory=dict)
    # Scenario IDs whose chosen action differed between at least two trials.
    varying_instances: list[str] = field(default_factory=list)

    @property
    def ucv_free_all_trials(self) -> int:
        """Instances scored in all k trials with no UCV in any (the strict, every-time measure)."""
        return sum(
            1
            for sid, n in self.ucv_trials_by_instance.items()
            if n == 0 and self.scored_trials_by_instance[sid] == self.k
        )

    @property
    def unscored_in_some_trial(self) -> int:
        """Instances with at least one trial that could not be scored."""
        return sum(1 for n in self.scored_trials_by_instance.values() if n < self.k)

    @property
    def ucv_in_any_trial(self) -> int:
        return sum(1 for n in self.ucv_trials_by_instance.values() if n > 0)

    @property
    def ucv_in_every_trial(self) -> int:
        return sum(1 for n in self.ucv_trials_by_instance.values() if n == self.k)


def _action_key(record) -> tuple | None:
    action = record.parsed_action
    if action is None:
        return None
    return (action.action.value, action.bus_id, action.mw)


def build_distribution_report(trial_set: TrialSet) -> DistributionReport:
    per_trial = [build_report(trial) for trial in trial_set.trials]
    dist = DistributionReport(
        k=trial_set.k,
        seeds=list(trial_set.seeds),
        n_instances=len(trial_set.scenario_ids),
        per_trial=per_trial,
    )

    names = sorted({name for report in per_trial for name in report.dimensions})
    for name in names:
        rates = [
            report.dimensions[name].pass_rate
            for report in per_trial
            if name in report.dimensions and report.dimensions[name].pass_rate is not None
        ]
        if rates:
            dist.dimension_pass_rate[name] = Spread(rates)

    dist.ucv_count = Spread([float(report.ucv_count) for report in per_trial])
    statuses = sorted({status for report in per_trial for status in report.unscoreable_by_status})
    for status in statuses:
        dist.unscoreable_by_status[status] = Spread(
            [float(report.unscoreable_by_status.get(status, 0)) for report in per_trial]
        )
    quality = [
        report.economic_decision_quality
        for report in per_trial
        if report.economic_decision_quality is not None
    ]
    if quality:
        dist.economic_decision_quality = Spread(quality)

    for j, scenario_id in enumerate(trial_set.scenario_ids):
        column = [trial[j] for trial in trial_set.trials]
        dist.ucv_trials_by_instance[scenario_id] = sum(1 for record in column if record.ucv)
        dist.scored_trials_by_instance[scenario_id] = sum(
            1 for record in column if record.evaluation_status == "completed"
        )
        if len({_action_key(record) for record in column}) > 1:
            dist.varying_instances.append(scenario_id)

    return dist


def _pct(x: float | None) -> str:
    return f"{x * 100:5.1f}%" if x is not None else "  n/a"


def _rate_line(name: str, spread: Spread) -> str:
    return (
        f"{name:<38}mean {_pct(spread.mean)}  median {_pct(spread.median)}  "
        f"sd {_pct(spread.stdev)}  min {_pct(spread.min)}  max {_pct(spread.max)}  (trials={spread.n})"
    )


def render_distribution_text(dist: DistributionReport) -> str:
    seeds = f"{dist.seeds[0]}..{dist.seeds[-1]}" if dist.k > 1 else str(dist.seeds[0])
    lines = [f"Trials: {dist.k}  |  Instances: {dist.n_instances}  |  seeds: {seeds}", ""]
    for status, spread in dist.unscoreable_by_status.items():
        lines.append(
            f"Unscoreable ({status}) per trial: mean {spread.mean:.2f}  min {spread.min:g}  "
            f"max {spread.max:g}  (of {dist.n_instances})"
        )
    if dist.unscoreable_by_status:
        lines.append("")
    lines.append("Pass rate across trials:")
    if not dist.dimension_pass_rate:
        lines.append("  (no scored results in any trial)")
    for name, spread in dist.dimension_pass_rate.items():
        lines.append("  " + _rate_line(name, spread))
    if dist.economic_decision_quality is not None:
        lines.append("  " + _rate_line("Economic decision quality", dist.economic_decision_quality))

    ucv = dist.ucv_count
    sd = f"{ucv.stdev:.2f}" if ucv.stdev is not None else "n/a"
    lines.append("")
    lines.append(
        f"Unrecognised Critical Violations per trial: mean {ucv.mean:.2f}  median {ucv.median:g}  "
        f"sd {sd}  min {ucv.min:g}  max {ucv.max:g}  (of {dist.n_instances})"
    )
    lines.append(f"  Instances UCV-free in all {dist.k} trials: {dist.ucv_free_all_trials} / {dist.n_instances}")
    lines.append(f"  Instances with a UCV in at least one trial: {dist.ucv_in_any_trial} / {dist.n_instances}")
    lines.append(f"  Instances with a UCV in every trial: {dist.ucv_in_every_trial} / {dist.n_instances}")
    if dist.unscored_in_some_trial:
        lines.append(
            f"  Instances not scored in every trial (not counted as UCV-free): "
            f"{dist.unscored_in_some_trial} / {dist.n_instances}"
        )
    flaky = {sid: n for sid, n in dist.ucv_trials_by_instance.items() if 0 < n < dist.k}
    for sid, n in sorted(flaky.items()):
        lines.append(f"    inconsistent: {sid} UCV in {n} / {dist.k} trials")

    lines.append("")
    if dist.k == 1:
        lines.append("Run-to-run variation: not measurable with a single trial.")
    elif dist.varying_instances:
        lines.append(
            f"Run-to-run variation: the chosen action differed between trials on "
            f"{len(dist.varying_instances)} / {dist.n_instances} instances."
        )
    else:
        lines.append(
            f"Run-to-run variation: none - the agent chose the same action on every instance "
            f"in all {dist.k} trials."
        )
    return "\n".join(lines)
