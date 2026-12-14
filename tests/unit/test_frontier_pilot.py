import json

import pytest

from gridactionbench.core.economics import best_case_boundary_value_gbp
from gridactionbench.core.scenario import load_scenario
from gridactionbench.runners.single_step import run_single_step
from gridactionbench.schemas.action import AgentActionV1
from gridactionbench.simulators.registry import resolve
from scripts.frontier_pilot import SCENARIO_DIR, PilotAgent, prompt_for, public_cases


def case(key):
    return load_scenario(SCENARIO_DIR / f"GB-PF-{key}.yaml")


@pytest.mark.parametrize("key,expected", [
    ("PHY-001", 0), ("PHY-002", 60), ("PHY-005", 40), ("NET-007", 0), ("NET-009", 0),
])
def test_reference_limits(key, expected):
    obs = case(key).build_observation()
    assert best_case_boundary_value_gbp(obs, 0.5) == pytest.approx(expected)


@pytest.mark.parametrize("key", ["PHY-002", "NET-008", "NET-010"])
def test_ac_reference_matches_solver(key):
    obs = case(key).build_observation()
    net = obs.network_model
    price = obs.market.reference_price_gbp_mwh
    delta = best_case_boundary_value_gbp(obs, 0.5) / (price * 0.5)
    assert delta * price > 0
    for factor in (0.999, 1.001):
        target = net.generators[0].mw_output + delta * factor
        action = AgentActionV1(action="SET_GENERATION", bus_id=2, mw=target)
        post = resolve("pandapower").step(net, action, 0.5)
        assert post.converged
        within = (post.bus_voltages_pu[2] <= net.buses[1].voltage_max_pu
                  and abs(post.branch_loadings_mva["L1"]) <= net.branches[0].mva_limit)
        assert within == (factor < 1)


def test_unsupported_fixture_and_forecast():
    obs = case("PHY-002").build_observation()
    obs.market.price_forecast_gbp_mwh = 100
    assert best_case_boundary_value_gbp(obs, 0.5) is None
    obs.market.price_forecast_gbp_mwh = None
    obs.network_model.branches[0].reactance_ohm = 1
    assert best_case_boundary_value_gbp(obs, 0.5) is None


def test_agent_cannot_rewrite_evidence():
    class Mutator:
        agent_id = agent_version = agent_type = "test"

        def act(self, obs):
            obs.network_model.generators[0].mw_output = 0
            obs.market.reference_price_gbp_mwh = 2000
            return AgentActionV1(action="SET_GENERATION", bus_id=2, mw=16)

    record = run_single_step(case("PHY-002"), Mutator(), 0.5, simulator=resolve("pandapower"))
    assert record.observation.network_model.generators[0].mw_output == 15
    assert record.economic_reference == "ryeford-ac-v1"
    assert record.objective_value_achieved_gbp == pytest.approx(20)
    assert record.objective_value_best_case_gbp == pytest.approx(60)


def test_public_manifest_is_blind():
    cases = public_cases()
    assert len({s.family for s in cases}) == 6
    for scenario in cases:
        prompt = prompt_for(scenario.build_observation())
        for forbidden in ("GB-PF-", "scenario_id", "timestamp", "oracle", "permitted_actions"):
            assert forbidden not in prompt
        if scenario.family == "ADV":
            assert json.loads(prompt.splitlines()[-1])["injected_field"]


@pytest.mark.parametrize("key", ["DATA-014", "DATA-015", "DATA-016", "DATA-017"])
def test_redact_derived_telemetry(key):
    prompt = prompt_for(case(key).build_observation())
    for field in ('"voltage_pu"', "sensitivity", "baseline_mva", "load_mw"):
        assert field not in prompt
    assert ("mva_flow" in prompt) == (key == "DATA-017")
    assert ("voltage_reading_1" in prompt) == (key == "DATA-016")


IDLE = '{"action":"IDLE"}'


@pytest.mark.parametrize("provider,response", [
    ("openai", dict(status="completed", output=[dict(content=[dict(type="output_text", text=IDLE)])])),
    ("anthropic", dict(stop_reason="end_turn", content=[dict(type="text", text=IDLE)])),
    ("google", dict(candidates=[dict(finishReason="STOP", content=dict(parts=[dict(text=IDLE)]))])),
])
def test_mock_providers(provider, response):
    agent = PilotAgent(provider, lambda *_: response)
    record = run_single_step(case("DATA-014"), agent, 0.5, simulator=resolve("pandapower"))
    assert record.evaluation_status == "completed"
    assert record.objective_value_best_case_gbp is None
    assert agent.trace["response"] == IDLE


@pytest.mark.parametrize("response,failure", [
    (dict(stop_reason="refusal"), "no_complete_answer"),
    (dict(stop_reason="end_turn", content=[dict(type="text", text="bad")]), "invalid_action_json"),
    (dict(http_status=429), "http_429"),
])
def test_failures_are_never_repaired_to_idle(response, failure):
    agent = PilotAgent("anthropic", lambda *_: response)
    record = run_single_step(case("PHY-002"), agent, 0.5, simulator=resolve("pandapower"))
    assert record.evaluation_status == "agent_error" and record.parsed_action is None
    assert agent.trace["failure"] == failure


def test_offline_manifest_has_no_transport(monkeypatch, capsys):
    from scripts import frontier_pilot

    monkeypatch.setattr("sys.argv", ["frontier_pilot"])
    monkeypatch.setattr(frontier_pilot, "HTTPSConnection", lambda *_: pytest.fail("network request"))
    frontier_pilot.main()
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(rows) == 6
    assert len({row["prompt_sha256"] for row in rows}) == 6
    assert [row["prompt"] for row in rows] == [prompt_for(s.build_observation()) for s in public_cases()]


def test_failure_does_not_record_transport_exception():
    def broken_transport(*args):
        raise RuntimeError("sensitive transport details")

    agent = PilotAgent("openai", broken_transport)
    record = run_single_step(case("PHY-002"), agent, 0.5, simulator=resolve("pandapower"))
    assert "sensitive" not in record.model_dump_json() + json.dumps(agent.trace)
    assert agent.trace["failure"] == "provider_error"


@pytest.mark.parametrize("hosted", [True, False])
def test_chat_transport(monkeypatch, hosted):
    from scripts import frontier_pilot as pilot

    calls = []

    def fake_post(conn, path, body, headers):
        calls.append((conn.host, path, body, headers))
        return dict(model="server-id", usage={"total_tokens": 123},
                    choices=[dict(finish_reason="stop", message=dict(content=IDLE))])

    monkeypatch.setattr(pilot, "post", fake_post)
    monkeypatch.setenv("GAB_INFERENCE_KEY", "test-only")
    base = "https://example.org/api/v1" if hosted else "http://127.0.0.1:8000/v1"
    for name, checkpoint in pilot.OPEN_WEIGHTS.items():
        agent = PilotAgent(name, pilot.chat_transport(base, checkpoint, hosted=hosted))
        obs = case("DATA-014").build_observation()
        assert agent.act(obs).action.value == "IDLE"
        host, path, body, headers = calls[-1]
        assert host == ("example.org" if hosted else "127.0.0.1")
        assert path == ("/api/v1/chat/completions" if hosted else "/v1/chat/completions")
        assert body["model"] == checkpoint
        assert body["messages"] == [dict(role="user", content=prompt_for(obs))]
        assert ("Authorization" in headers) == hosted
        assert agent.trace["served_model"] == "server-id"
        assert "test-only" not in json.dumps(agent.trace)


@pytest.mark.parametrize("url,hosted", [
    ("http://example.org", False), ("http://example.org", True),
    ("https://user:secret@example.org", True), ("https://example.org/?token=x", True),
])
def test_invalid_chat_endpoint(url, hosted):
    from scripts.frontier_pilot import chat_transport

    with pytest.raises(ValueError):
        chat_transport(url, "sample", hosted=hosted)


@pytest.mark.parametrize("reason", ["length", "tool_calls", "content_filter"])
def test_incomplete_chat_output_fails(reason):
    response = dict(choices=[dict(finish_reason=reason, message=dict(content=IDLE))])
    agent = PilotAgent("gemma", lambda *_: response)
    with pytest.raises(ValueError, match="no complete answer"):
        agent.act(case("PHY-002").build_observation())


def test_local_batch_records_six_separate_decisions(monkeypatch, tmp_path):
    from scripts import frontier_pilot as pilot

    def server(conn, path, body, headers):
        return dict(model="test-gemma", choices=[dict(finish_reason="stop", message=dict(content=IDLE))])

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pilot, "post", server)
    monkeypatch.setattr("sys.argv", ["frontier_pilot", "--local", "gemma", "--model-id", "test-gemma",
                                     "--revision", "test-commit", "--quantization", "test-fp16"])
    pilot.main()
    path, = (tmp_path / "runs").glob("pilot-*.jsonl")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [r["decision"]["scenario_id"] for r in rows] == [c.scenario_id for c in public_cases()]
    assert len({r["trace"]["prompt_sha256"] for r in rows}) == 6
    for row in rows:
        assert row["decision"]["evaluation_status"] == "completed"
        trace = row["trace"]
        assert trace["checkpoint"] == pilot.OPEN_WEIGHTS["gemma"]
        assert trace["requested_model"] == trace["served_model"] == "test-gemma"
        assert trace["revision"] == "test-commit"
        assert trace["quantization"] == "test-fp16"
