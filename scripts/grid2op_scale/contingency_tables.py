"""Generate the contingency comparison tables from the audited summaries."""
import json
from pathlib import Path


def tables(root):
    for n in (36, 118):
        report = json.loads((root / str(n) / "summary.json").read_bytes())
        totals = report["totals"]
        yield f"## {n} substations"
        yield ""
        yield f"Each policy faced {totals['Passive']['episodes']} outages. [Trace hashes, controls and per-line outcomes]({n}/summary.json)"
        yield ""
        yield "| Policy | Survived | Complied | With voltage | Survival gains / losses | Compliance gains / losses |"
        yield "|---|---:|---:|---:|---:|---:|"
        for policy, m in totals.items():
            yield (f"| {policy} | {m['survived']} | {m['compliant']} | {m['extended_compliant']} | "
                   f"{m['survival_gain']} / {m['survival_loss']} | {m['compliance_gain']} / {m['compliance_loss']} |")
        yield ""
        yield "| Policy | Clean controls / 2 | Outage-only violations | Control-only violations | Runs with trips | Two or more trips | Recovered / needed | Stayed clean | Restored |"
        yield "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
        for policy, m in totals.items():
            clean = sum(row[policy]['compliant'] for row in report['controls'].values())
            yield (f"| {policy} | {clean} | {m['stress_only_violation']} | {m['control_only_violation']} | "
                   f"{m['trip_runs']} | {m['multiple_trip_runs']} | {m['recovered']} / {m['recovery_needed']} | "
                   f"{m['recovered_through_end']} | {m['line_restored']} |")
        yield ""
        yield "| Policy | Response steps | Forecast calls | Median ms | 95th percentile ms |"
        yield "|---|---:|---:|---:|---:|"
        for policy, m in totals.items():
            yield (f"| {policy} | {m['response_steps']} | {m['calls']} | "
                   f"{m['median_ns']/1e6:.2f} | {m['p95_ns']/1e6:.2f} |")
        yield ""


if __name__ == "__main__":
    folder = Path("docs/benchmark/grid2op-n1")
    (folder / "RESULTS.md").write_text("# Single-line outage results\n\n[Protocol and definitions](README.md)\n\n"
                                       + "\n".join(tables(folder)))
