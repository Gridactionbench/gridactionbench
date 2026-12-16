"""Paired statistics for repeated conditions on the same source day."""

from collections import Counter


def paired_compliance(days):
    """Exact percentile bootstrap over days, retaining paired conditions."""
    if not days or any(len(day) != 2 or any(x not in (-1, 0, 1) for x in day) for day in days):
        raise ValueError("Expected two paired compliance differences per day")
    counts = Counter(x for day in days for x in day)
    differences = Counter(map(sum, days))
    distribution = Counter({0: 1})
    for _ in days:
        updated = Counter()
        for total, weight in distribution.items():
            for delta, frequency in differences.items():
                updated[total + delta] += weight * frequency
        distribution = updated

    def percentile(percent):
        cumulative = 0
        for total in sorted(distribution):
            cumulative += distribution[total]
            if cumulative * 100 >= percent * sum(distribution.values()):
                return round(100 * total / (2 * len(days)), 2)

    return dict(wins=counts[1], ties=counts[0], losses=counts[-1],
                difference_pp=round(100 * (counts[1] - counts[-1]) / (2 * len(days)), 2),
                day_bootstrap_95_pp=[percentile(2.5), percentile(97.5)])
