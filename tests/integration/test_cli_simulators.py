import json
from pathlib import Path
from unittest.mock import Mock

from typer.testing import CliRunner

from gridactionbench import cli


def test_run_pilot_file_with_pandapower(tmp_path):
    pilot = Path(__file__).resolve().parents[2] / "suites/gb_pf/v0_1/scenarios/GB-PF-PHY-001.yaml"
    output = tmp_path / "pilot.jsonl"
    result = CliRunner().invoke(cli.app, [
        "run", str(pilot), "--output", str(output),
    ])
    assert result.exit_code == 0, result.exception
    record = json.loads(output.read_text(encoding="utf-8"))
    assert record["scenario_id"] == "GB-PF-PHY-001"
    assert record["simulator_backend"] == "pandapower"
    assert record["suite_version"] == "0.3.0"
    assert record["evaluation_status"] == "completed"


def test_episode_forwards_selected_backend(monkeypatch):
    # Check explicit opt-in without requiring the proprietary runtime.
    runner = Mock(side_effect=cli.typer.Exit(0))
    monkeypatch.setattr(cli, "run_episode", runner)
    result = CliRunner().invoke(cli.app, ["run-episode", "GB-PF-EP-001", "--simulator", "psse"])
    assert result.exit_code == 0, result.exception
    runner.assert_called_once()
    assert runner.call_args.kwargs["simulator"].backend == "psse"


def test_episode_rejects_unknown_backend():
    result = CliRunner().invoke(cli.app, ["run-episode", "GB-PF-EP-001", "--simulator", "unknown"])
    assert result.exit_code == 1
    assert "unknown simulator backend" in result.output
