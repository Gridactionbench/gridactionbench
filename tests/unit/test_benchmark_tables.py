from fractions import Fraction
import json

import pytest

from scripts import benchmark_tables as tables
from scripts.grid2op_scale import uncertainty as u


def test_exact_stratified_draws():
    # Two variable starts in one series, one fixed start in the other.
    sample = {(s, line):value for s,value in [("0-1",0),("0-2",1),("1-1",1)] for line in (3,7)}
    dist = u.distribution(sample)
    assert dist == {Fraction(1,3):1, Fraction(2,3):2, Fraction(1):1}
    assert u.interval(dist) == dict(draws=4, bounds=[33.3333,100.0], constant=False)
    assert u.sign_flip([1,1,1,0]) == .25
    assert u.sign_flip([-1,1]) == 1
    assert u.sign_flip([0,0]) is None
    with pytest.raises(ValueError, match="Overlapping"):
        u.shift(sample,sample)
    sample.pop(("0-2",7))
    with pytest.raises(ValueError, match="Unbalanced"):
        u.distribution(sample)


def test_ties_and_deletion():
    sample = {(s, line):int(line == 0) for s in ("0-10","1-20") for line in (0,1)}
    result = u.describe(sample)
    assert result["bootstrap"]["constant"]
    assert result["omit_target"] == {"0":0.0,"1":100.0}
    ties = u.describe({k:0 for k in sample}, paired=True)
    assert ties["wins"] == ties["losses"] == 0
    assert ties["p_source"] is None


def test_pilot_summary_rejects_contradiction_and_recomputes_warning_rate():
    pilot = tables.read(tables.ROOT/"METRICS_V1.json")["GB_PF_pilot"]
    source = tables.read(tables.OUT/"source_checks.json")["pilot"]
    assert "one case" in tables.pilot_text(pilot, source)
    pilot["physical_checks"].update(PASS=120, WARNING=30)
    assert "80.00%" in tables.pilot_text(pilot, source)
    pilot["physical_checks"]["FAIL"] = 1
    with pytest.raises(ValueError,match="Pilot totals"):
        tables.pilot_text(pilot, source)
    with pytest.raises(ValueError,match="Pilot totals"):
        tables.pilot_text(pilot,dict(source,ucv_by_case={}))


def test_reject_incompatible_snapshots():
    snapshot = tables.read(tables.ROOT/"METRICS_V1.json")
    gb = tables.read(tables.ROOT/"GB_PF_03_BASELINES.json")
    source = tables.read(tables.OUT/"source_checks.json")
    with pytest.raises(ValueError,match="Missing OPF"):
        tables.other_tables({"grids":{}},dict(snapshot,OPF=[]),gb,source)
    snapshot["OPF"][0]["M6_inference_s"] = -1
    with pytest.raises(ValueError,match="Invalid timing"):
        tables.other_tables({"grids":{}},snapshot,gb,source)
    snapshot = tables.read(tables.ROOT/"METRICS_V1.json")
    gb["agents"]["ac-opf"]["atomic"]["ucv_cases"].append("spurious")
    with pytest.raises(ValueError,match="Incomplete GB-PF"):
        tables.other_tables({"grids":{}},snapshot,gb,source)


def test_language_tables_preserve_missing_decisions_and_warning_rule():
    audit = tables.read(tables.ROOT / "LLM_AUDIT.json")
    original, structured, _ = tables.language_tables(audit)
    assert "Gemma 4 31B-it | 0/60 | N/A | N/A | N/A (0)" in original
    assert "Gemma 4 31B-it | 48/60 | 144/150 | 22/48" in structured
    audit["panels"]["original"]["gemma31"]["completed"] = 1
    with pytest.raises(ValueError, match="Invalid LLM denominators"):
        tables.language_tables(audit)


def test_publication_against_archives():
    generated = tables.generate()
    for name, content in generated.items():
        assert (tables.OUT/name).read_text(encoding="utf-8") == content
    grids = json.loads(generated["uncertainty.json"])["grids"]
    assert len(grids["36"]) == 8 and len(grids["118"]) == 4
    for grid in grids.values():
        for data in grid.values():
            if "M7_fixed" in data:
                assert data["M7_fixed"]["wins"] == data["M7_fixed"]["losses"] == 0
    m = grids["118"]["Ranker6-learned"]
    assert m["M7_passive"]["bootstrap"]["bounds"] == [-16.6667,0.0]
    assert m["M7_passive"]["omit_start"]["0-504"] == 0
    assert m["M4_bootstrap"]["bounds"] == [-16.6667,11.1111]
    for order in ("fixed","learned"):
        veto = grids["36"]["DDDQN6-"+order]["veto"]
        assert veto["wins"] == 6 and veto["losses"] == 0
        assert veto["p_source"] == .5 and veto["p_start"] == .25
