"""Exercise the selection rules with disposable, public data only."""

from collections import Counter

import pytest

from scripts import build_holdout_bank as bank


def test_collision_checks_use_visible_information():
    cases = bank.generate(seed=20261214, n_per_template=10)
    visible = {bank.fingerprint(c) for c in cases}
    assert len(visible) == 199
    assert len(visible & {bank.fingerprint(c) for c in bank.generate()}) == 4
    copy = cases[0].model_copy(update={"scenario_id": "different"})
    assert bank.fingerprint(copy) == bank.fingerprint(cases[0])
    with pytest.raises(ValueError, match="Duplicate"):
        bank.verify([copy, cases[0]], set())


def test_selection_replenishes_in_template_and_excludes_public_views():
    blocked = bank.public_fingerprints()
    first = bank.generate(seed=12345, n_per_template=1)[0]
    blocked.add(bank.fingerprint(first))
    rejected_once = False

    def mock_checks(fn, batch):
        nonlocal rejected_once
        for _ in batch:
            yield None if rejected_once else "reference"
            rejected_once = True

    cases, reasons = bank.select(12345, blocked, mock_checks)
    bank.verify(cases, blocked)
    assert len(cases) == 200
    assert reasons["public_overlap"] and reasons["hidden_threshold"]
    assert reasons["reference"] == 1
    counts = Counter(c.scenario_id.removeprefix("GB-PF-GEN-").rsplit("-", 1)[0] for c in cases)
    assert counts == bank.quotas()
    with pytest.raises(ValueError, match="public overlap"):
        bank.verify(cases, {bank.fingerprint(cases[0])})
    with pytest.raises(ValueError, match="Coverage"):
        bank.verify(cases[:-1], set())


@pytest.mark.parametrize("seed", [42, 20261214])
def test_bank_rejects_known_public_draws(seed):
    with pytest.raises(ValueError, match="Public seed"):
        bank.select(seed, set(), map)
