"""Audit the locked panel against physical observations without the simulator."""
import json
import lzma

import pytest

from scripts.grid2op_scale import crosscheck, final_panel as final
from scripts.grid2op_scale.verify import PINS


def test_no_replacement_windows():
    manifest = final.verify_lock()
    source = manifest["grids"]["36"]["sources"][0]
    source["test"].append(source["validation"][0])
    with pytest.raises(ValueError, match="Outside test"):
        final.jobs(manifest)


def test_final_scores_and_independent_reconstruction():
    data = final.summarize()
    assert data == json.loads(final.SUMMARY.read_bytes())
    count = 0
    for n, ep, offset, _, policies in final.jobs(final.verify_lock()):
        panel = data["grids"][str(n)]
        spec = PINS["grids"][str(n)]
        key = f"{ep}-{offset}"
        cases = {line:values for k,line,values in panel["cases"] if k == key}
        with lzma.open(final.TRACES / final.v.path(n, ep, offset).name) as stream:
            for line, raw in zip(final.v.lines(n), stream, strict=True):
                base, changes = json.loads(raw)
                for p in policies:
                    old = crosscheck.outcome(base[p], spec)
                    new = crosscheck.outcome(changes.get(p,base[p]), spec)
                    if line < 0:
                        assert [old[1],new[1]] == panel["controls"][key][p][:2]
                    else:
                        assert new + old[:2] == cases[line][p][:5]
                    count += 1
    assert count == 224
    for n, panel in data["grids"].items():
        for p, m in panel["metrics"].items():
            assert m["M1"]["n"] == (15 if n == "36" else 12)
            assert m["M4"]["validation"]["n"] == 18
            assert m["M4"]["test"] == m["M1"]
            assert m["M1"]["count"] <= m["M2"]["count"]
            if p.endswith("-learned"):
                fixed = panel["metrics"][m["M7_fixed"]["reference"]]
                assert m["M7_fixed"]["wins"] - m["M7_fixed"]["losses"] == (
                    m["M1"]["count"] - fixed["M1"]["count"])
