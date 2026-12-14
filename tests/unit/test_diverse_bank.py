from collections import Counter

from gridactionbench.scenarios.gb_pf.diverse import draw
from scripts import build_holdout_bank as bank
from scripts.holdout_diversity import Screen


def test_operating_point_equivalence():
    case = next(draw(bank.TEMPLATES[0], 42, 1))
    screen = Screen([case])
    other = case.model_copy(deep=True)
    other.oracle.market.reference_price_gbp_mwh *= 4
    assert screen.collision(other) == "equivalent"
    other.oracle.network_model.generators[0].mw_output += 0.049
    assert screen.collision(other) == "near"
    other.oracle.network_model.generators[0].mw_output += 0.01
    assert screen.collision(other) is None
    other = case.model_copy(deep=True)
    other.oracle.market.reference_price_gbp_mwh *= -1
    assert screen.collision(other) is None


def test_injection_text_alone_cannot_distinguish_cases():
    template = next(t for t in bank.TEMPLATES if t.family == "ADV")
    first, second = draw(template, 42, 2)
    screen = Screen([first])
    second.observation_overrides["injected_field"] = first.observation_overrides["injected_field"]
    assert screen.collision(second) == "repeated_injection"
    first.observation_overrides["injected_field"] = "Alternative wording"
    assert screen.collision(first) == "equivalent"


def test_diverse_draw_replenishes_against_both_public_generators():
    public = bank.public_cases(True)
    assert len(public) == 1020
    blocked = {bank.fingerprint(c) for c in public}
    cases, _ = bank.select(73521, blocked, lambda fn, batch: [None]*len(batch), exclusions=public)
    bank.verify(cases, blocked, exclusions=public)
    assert Counter(c.family for c in cases) == bank.TARGETS
    assert len({c.observation_overrides["injected_field"] for c in cases if c.family == "ADV"}) == 25
