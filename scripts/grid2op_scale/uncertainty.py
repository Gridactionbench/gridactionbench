"""Descriptive uncertainty on paired outages. No simulation or model selection."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product

from .verify import require


def cells(panel, policy, index=1, comparator=None):
    result = {}
    for start, line, rows in panel["cases"]:
        key = start, line
        require(key not in result, "Duplicate case")
        value = rows[policy][index]
        other = rows[comparator[0]][comparator[1]] if comparator else 0
        require(value in (0,1) and other in (0,1), "Nonbinary outcome")
        result[key] = value-other
    return result


def blocks(values):
    grouped = defaultdict(dict)
    for (start, line), value in values.items():
        grouped[start][line] = value
    require(len(grouped) >= 2 and len({frozenset(r) for r in grouped.values()}) == 1,
            "Unbalanced target panel")
    return {start:sum(row.values()) for start,row in grouped.items()}


def distribution(values):
    """Enumerate ordered draws with replacement within each source, retaining multiplicities."""
    strata = defaultdict(list)
    for start, total in blocks(values).items():
        strata[start.split("-")[0]].append(total)
    require(len(strata) >= 2, "Insufficient series")
    totals = Counter({0:1})
    for group in strata.values():
        draws = Counter(map(sum, product(group, repeat=len(group))))
        combined = Counter()
        for a, x in totals.items():
            for b, y in draws.items():
                combined[a+b] += x*y
        totals = combined
    return {Fraction(total,len(values)):weight for total,weight in totals.items()}


def interval(dist):
    """Central 95% using the inverse empirical CDF. Flag point masses explicitly."""
    size = sum(dist.values())
    def quantile(n):
        cumulative = 0
        for value, weight in sorted(dist.items()):
            cumulative += weight
            if cumulative*40 >= size*n:
                return round(float(100*value), 4)
    return dict(draws=size, bounds=[quantile(1),quantile(39)], constant=len(dist)==1)


def shift(test, validation):
    require({s for s,_ in test}.isdisjoint(s for s,_ in validation), "Overlapping windows")
    require({k for _,k in test} == {k for _,k in validation}, "Different targets")
    a, b = distribution(test), distribution(validation)
    delta = Counter()
    for x, nx in a.items():
        for y, ny in b.items():
            delta[x-y] += nx*ny
    return interval(delta)


def sign_flip(totals):
    """Two-sided paired symmetry check. No information if all block totals tie."""
    nonzero = [v for v in totals if v]
    if not nonzero:
        return None
    observed = abs(sum(nonzero))
    extreme = sum(abs(sum(s*v for s,v in zip(signs,nonzero))) >= observed
                  for signs in product((-1,1),repeat=len(nonzero)))
    return extreme / 2**len(nonzero)


def describe(values, paired=False):
    totals = blocks(values)
    sources = Counter()
    for start, value in totals.items():
        sources[start.split("-")[0]] += value
    result = dict(n=len(values), total=sum(values.values()), estimate=round(100*sum(values.values())/len(values),4),
                  bootstrap=interval(distribution(values)), start_totals=totals)
    for label, index in (("start",lambda s,l:s), ("target",lambda s,l:l), ("source",lambda s,l:s.split("-")[0])):
        omit = {}
        for key in sorted({index(*k) for k in values}):
            kept = [v for k,v in values.items() if index(*k) != key]
            require(kept, "Empty deletion sample")
            omit[str(key)] = round(100*sum(kept)/len(kept),4)
        result["omit_"+label] = omit
    if paired:
        result.update(wins=sum(v>0 for v in values.values()), losses=sum(v<0 for v in values.values()),
                      p_source=sign_flip(sources.values()), p_start=sign_flip(totals.values()))
    return result


def analyze(test, validation):
    results = {}
    for n, panel in test["grids"].items():
        results[n] = {}
        for p, metrics in panel["metrics"].items():
            m1 = cells(panel,p)
            m2 = cells(panel,p,0)
            dev = cells(validation["grids"][n],p)
            out = dict(M1=describe(m1), M2=describe(m2), M4=metrics["M4"]["delta_pp"],
                       M4_bootstrap=shift(m1,dev), M6=metrics["M6"])
            require(sum(m1.values()) == metrics["M1"]["count"] and sum(m2.values()) == metrics["M2"]["count"],
                    "Different outcome totals")
            for key in ("M7_passive","M7_fixed"):
                reference = metrics[key]
                if not reference or p == reference["reference"]:
                    continue
                baseline = reference["reference"]
                effect = describe(cells(panel,p,1,(baseline,1)),paired=True)
                require(all(effect[k] == reference[k] for k in ("wins","losses")), "Unmatched pairs")
                out[key] = dict(effect, reference=baseline)
                out[key+"_survival"] = describe(cells(panel,p,0,(baseline,0)),paired=True)
            if p != "Passive":
                out["veto"] = describe(cells(panel,p,1,(p,4)),paired=True)
            results[n][p] = out
    return results
