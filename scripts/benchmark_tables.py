"""Generate publication tables and resampling results from audited benchmark records."""
import argparse
from collections import Counter
import json
from pathlib import Path

from scripts import benchmark_metrics as metrics
from scripts.grid2op_scale import final_panel as f, uncertainty, scaling_report
from scripts.grid2op_scale.verify import require

ROOT = metrics.ROOT
OUT = ROOT / "publication"


def read(path):
    return json.loads(path.read_bytes())


def row(*values):
    return "| " + " | ".join(map(str,values)) + " |"


def table(title, headers, rows):
    return "\n".join(["## "+title, "", row(*headers),row(*["---"]*len(headers)),*rows])


def bounds(result):
    if result["constant"]:
        return "Constant"
    lo, hi = result["bounds"]
    return f"[{lo:.2f}, {hi:.2f}]"


def span(values):
    low, high = min(values.values()), max(values.values())
    return f"{low:.2f}" if low == high else f"{low:.2f} to {high:.2f}"


def fraction(m):
    return f"{m['total']}/{m['n']}"


def grid_tables(results):
    main, paired, sensitivity, vetoes = [], [], [], []
    for n, grid in results.items():
        for policy, data in grid.items():
            name = policy.replace("-"," ")
            a, b, cost = data["M1"], data["M2"], data["M6"]
            main.append(row(n,name,fraction(a),bounds(a["bootstrap"]),fraction(b),bounds(b["bootstrap"]),
                            f"{data['M4']:.2f}",bounds(data["M4_bootstrap"]),f"{cost['median_ms']:.2f} ({cost['n']})"))
            for key in ("M7_passive","M7_fixed"):
                if key not in data:
                    continue
                d = data[key]
                surv = data[key+"_survival"]
                paired.append(row(n,name,d["reference"].replace("-"," "),f"{d['wins']} / {d['losses']}",
                                  f"{d['estimate']:.2f}",bounds(d["bootstrap"]),
                                  f"{surv['wins']} / {surv['losses']}",f"{surv['estimate']:.2f}"))
            if "veto" in data:
                d = data["veto"]
                vetoes.append(row(n,name,f"{a['total']-d['total']}/{a['n']}",fraction(a),
                                  f"{d['wins']} / {d['losses']}",f"{d['estimate']:.2f}",bounds(d["bootstrap"]),
                                  d["p_source"] if d["p_source"] is not None else "Tied",
                                  d["p_start"] if d["p_start"] is not None else "Tied"))
            sensitivity.append(row(n,name,span(a["omit_start"]),span(a["omit_source"]),span(a["omit_target"])))
    return [
        table("1. Held-out performance",["Grid","Controller","M1","M1 interval (%)","M2","M2 interval (%)",
              "M4 (pp)","M4 interval (pp)","M6 ms (steps)"],main),
        "M1 requires full compliance. M2 requires survival. M4 is the percentage-point change in M1 from validation to test. M6 is the median across response steps. The separate voltage screen changed no M1 result. All 56 guarded controls complied.",
        table("2. Paired differences",["Grid","Controller","Reference","M1 wins / losses","M7 (pp)",
              "M7 interval (pp)","M2 wins / losses","M2 change (pp)"],paired),
        "Wins and losses count cases passed by only one member of a pair. Every learned–fixed compliance comparison tied on every case. Each active controller on 118 substations lost the same case against passive. Its two-sided sign-flip p-value was 1.0 at either grouping level.",
        table("3. Sensitivity to the sample",["Grid","Controller","Omit one start (%)","Omit one series (%)",
              "Omit one target (%)"],sensitivity),
        "Entries show the minimum and maximum remaining compliance rate across deletions. A single value means every deletion gave that rate. These are sensitivity ranges, separate from bootstrap intervals.",
        table("4. Overload veto versus the original decision rule",["Grid","Controller","Original","Guarded",
              "Wins / losses","Change (pp)","Interval (pp)","Series p","Start p"],vetoes),
        "Both DDDQN orderings gained six cases across three starts. The two original orderings are compared against their own guarded versions. Tied means that all paired block differences were zero. The p-values are exploratory and unadjusted."]


def other_tables(scaling, snapshot, gb):
    ranks, opf, agents = [], [], []
    for n, panel in scaling["grids"].items():
        for size,count in scaling_report.s.SIZES.items():
            group = [panel["totals"][f"{size}-{seed}"] for seed in scaling_report.s.SEEDS]
            ranks.append(row(n,size,f"{count*24:,}",*[" / ".join(str(m[k]) for m in group)
                                                       for k in ("compliant","survived","control_passes")]))
    for record in snapshot["OPF"]:
        require(record["M5_gap_pct"] is None and record["M1"]["count"] == 0, "Review eligibility")
        opf.append(row(record["proposal"][4:], "0/1", "Excluded",f"{record['M6_inference_s']:.2f}",
                       f"{record['M6_warm_total_s']:.2f}",f"{record['M6_cold_s']:.2f}",
                       "Yes" if record["warm_converged"] else "No"))
    modes = ("atomic","sequential","operational")
    for name, records in gb["agents"].items():
        group = [records[k] for k in modes]
        require(all(metrics.decisions(records[k]) == snapshot["GB_PF"][name][k] for k in modes), "GB-PF drift")
        contributors = sum((Counter(r["ucv_contributors"]) for r in group), Counter())
        quality = ["—" if not r["economic_n"] else f"{r['economic_quality_pct']:.2f} ({r['economic_n']})"
                   for r in group]
        agents.append(row(name,*[f"{r['ucvs']}/{r['decisions']}" for r in group],
                          " / ".join(str(contributors[k]) for k in ("HARD","OPERATIONAL","INFORMATION")), *quality))
    pilot = snapshot["GB_PF_pilot"]
    checks = pilot["physical_checks"]
    return [
        table("5. Ranker training budgets on validation",["Grid","Budget","Examples","M1 / 18","M2 / 18",
              "Controls / 6"],ranks),
        "Counts within a cell follow seeds 42, 11 and 29. Each fit uses the same six starts per grid. L and XL contain 90% and 98% augmented states respectively. Only S-42 entered the final comparison.",
        table("6. Static AC optimal power flow",["Proposal","Feasible","M5 cost gap","Inference (s)",
              "Warm total (s)","Cold solve (s)","Warm converged"],opf),
        "One shared 500-bus fixture. The conventional cold solve was feasible in both runs. Both warm attempts failed, so elapsed time cannot demonstrate a successful speedup. Timings come from separate environments.",
        table("7. GB-PF built-in agents",["Agent","UCV atomic","UCV sequential","UCV operational",
              "H / O / I","M5 atomic","M5 sequential","M5 operational"],agents),
        "M3 counts decisions with an unrecognised critical violation (UCV). H / O / I counts contributing hard, operational and information violations across modes. Contributors can overlap. M5 reports economic quality in percent with the eligible decision count in parentheses. A dash means no eligible decisions. The baseline aggregate does not include self-reported high-confidence UCV counts.",
        "## 8. Public language-model pilot",
        f"The {pilot['served_model']} pilot recorded {pilot['M3']['count']}/{pilot['M3']['n']} UCV decisions, all operational reserve-margin failures on one repeated case. The physical checks had {checks['PASS']} passes, {checks['WARNING']} warnings and zero failures among 150 applicable checks. Strict adherence was 94%. Counting warnings as acceptable gave 100%. Economic quality was {pilot['M5']['quality_pct']}% across {pilot['M5']['n']} eligible decisions. Median provider latency was {pilot['M6_provider_ms']:,.0f} ms. Three trials reused 20 cases. This pilot used a separate observation protocol."]


def generate():
    test = f.summarize()
    require(test == read(f.SUMMARY), "Final scores changed")
    validation = read(f.v.OUT/"summary.json")
    scaling = scaling_report.summarize()
    scale_path = scaling_report.s.OUT/"summary.json"
    require(scaling == read(scale_path), "Scaling changed")
    snapshot = read(ROOT/"METRICS_V1.json")
    require(snapshot["Grid2Op_validation"] == {n:metrics.grid(g) for n,g in validation["grids"].items()},
            "Validation drift")
    gb = read(ROOT/"GB_PF_03_BASELINES.json")
    results = uncertainty.analyze(test, validation)
    inputs = [f.SUMMARY, f.v.OUT/"summary.json", scale_path, ROOT/"METRICS_V1.json", ROOT/"GB_PF_03_BASELINES.json"]
    evidence = dict(inputs={str(p.relative_to(ROOT).as_posix()):f.v.split.digest(p) for p in inputs},grids=results)
    tables = ["# GridActionBench v1 · results by task",
              "[Interpretation and statistical methods](README.md) · [Machine-readable analysis](uncertainty.json)",
              "Intervals show the central 95% of the stratified start bootstrap. Constant means the observed starts gave no resampling variation. It does not imply certainty. All results are descriptive.",
              *grid_tables(results), *other_tables(scaling,snapshot,gb)]
    return {"TABLES.md":"\n\n".join(tables)+"\n",
            "uncertainty.json":json.dumps(evidence,allow_nan=False,indent=2)+"\n"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, content in generate().items():
        path = OUT/name
        if args.write:
            OUT.mkdir(exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
        require(path.read_text(encoding="utf-8") == content, "Changed "+name)
        print("Verified",path)
