import pytest
from scripts import openrouter_public as router


@pytest.mark.parametrize("profile", router.ROUTES)
def test_router(profile, monkeypatch):
    model, tag, provider, *_ = router.ROUTES[profile]

    def post(conn, path, body, headers):
        assert conn.host == "openrouter.ai"
        assert body["model"] == model
        assert body["provider"]["only"] == [tag]
        assert body["provider"]["allow_fallbacks"] is False
        assert body["max_tokens"] == 4096
        return dict(provider=provider, model=model, usage=dict(cost=.005, prompt_tokens=800,
                    completion_tokens=100), choices=[dict(finish_reason="stop",
                    message=dict(content='{"action":"IDLE"}'))])

    monkeypatch.setattr(router.p, "post", post)
    agent = router.agent_for(profile, "dummy")
    agent.act(router.p.public_cases()[0].build_observation())
    assert router.charge(profile, agent.trace) == router.Decimal(".005")
    agent.trace["upstream"] = "unexpected"
    with pytest.raises(ValueError):
        router.charge(profile, agent.trace)

def test_structured_budget_and_body():
    from scripts import openrouter_structured as s
    for profile in s.ROUTES:
        body, reserve = router.request(profile, "same", routes=s.ROUTES, response_format=s.FORMAT)
        assert body["response_format"]["json_schema"]["strict"]
        assert not body["response_format"]["json_schema"]["schema"]["additionalProperties"]
        assert body["messages"][0]["content"] == "same"
        budget = s.Budget(router.CAP - reserve)
        budget.adjust(reserve)
        with pytest.raises(ValueError):
            budget.adjust(reserve)
    assert "response_format" not in router.request("qwen4", "same")[0]


@pytest.mark.parametrize("invalid", [None, -1, "NaN", "Infinity"])
def test_invalid_gateway_cost_rejected(invalid):
    model, _, provider, *_ = router.ROUTES["qwen4"]
    trace = dict(served_model=model, upstream=provider,
                 usage=dict(prompt_tokens=10, completion_tokens=2, cost=invalid))
    with pytest.raises(ValueError):
        router.charge("qwen4", trace)


def test_published_tables_match_replayed_aggregates():
    import json
    from pathlib import Path
    from scripts import openrouter_structured as structured

    root = Path("docs/benchmark")
    audit = json.loads((root / "LLM_AUDIT.json").read_bytes())
    assert audit["schema_sha256"] == structured.DIGEST
    assert audit["unique_gateway_generations"] == 660
    assert audit["scored_attempts"] == 720
    names = {"GPT-6.3 Astra": "openai", "Claude Fable 5.2": "anthropic",
             "Gemini 4 Carbon": "google", "DeepSeek V4.1 Flash 1017": "deepseek",
             "Qwen4 35B-A3B": "qwen4", "Gemma 4 31B-it": "gemma31"}
    text = (root / "OPENROUTER_RESULTS.md").read_text(encoding="utf8")
    total = router.Decimal(0)
    for mode, section in zip(("original", "structured"),
                             text.split("## Supplementary structured-output comparison"), strict=True):
        seen = set()
        for line in section.splitlines():
            if not line.startswith("| "):
                continue
            name, *cells = line.strip("| ").split(" | ")
            if name == "Model":
                continue
            profile = names[name]
            assert profile not in seen
            seen.add(profile)
            row = audit["panels"][mode][profile]
            n = row["completed"]
            assert n + sum(row["errors"].values()) == row["attempts"] == 60
            assert sum(row["ucv_by_case"].values()) == row["ucv"] <= n
            assert row["economic_n"] <= n
            phy = row["physical"]
            applicable = sum(phy.get(result, 0) for result in ("PASS", "WARNING", "FAIL"))
            checks = f"{phy.get('PASS', 0)}/{applicable}" if applicable else "N/A"
            ucv = f"{row['ucv']}/{n}" if n else "N/A"
            cost = row["openrouter_usd"]
            total += router.Decimal(cost or "0")
            prefix = [f"{n}/60", checks, ucv]
            if mode == "structured":
                original = audit["panels"]["original"][profile]["completed"]
                prefix = [f"{original}/60", f"{n}/60", ucv, checks]
            quality = f"{row['economic_pct']:.2f}% ({row['economic_n']})" if row["economic_n"] else "N/A (0)"
            assert cells == prefix + [quality,
                                      f"{row['median_api_ms']:g}",
                                      f"{router.Decimal(cost):.6f}" if cost else "Direct"]
        assert seen == set(names.values())
    assert total == router.Decimal(audit["scored_gateway_usd"])
