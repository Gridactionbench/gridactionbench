# GridActionBench v1 · uncertainty and sensitivity

The [research report](PAPER.md) covers all four tracks. Sections 9 and 10 of the publication tables include both response formats from the [31 December LLM rerun](../OPENROUTER_RESULTS.md). Section 8 is the earlier December Claude pilot, scored with evaluator set 1.2.0. It is not part of the rerun's 720 attempts.

The [quality audit](QUALITY_AUDIT.md) documents which results were reproduced from simulation, which were checked against saved records and which limitations remain.

[Publication tables](TABLES.md) · [Full numerical results](uncertainty.json) · [Final test](../grid2op-n1/test-v1/README.md) · [Protocol lock](../grid2op-n1/test-v1/protocol.json)

## Findings

**Learned action ordering produced no additional compliant cases in the final test.** For Ranker6, PPO6 and DDDQN6 on 36 substations, each learned ordering and its fixed counterpart passed the same 10/15 cases. On 118 substations, both Ranker6 orderings passed the same 7/12. Zero discordant cases leave the paired compliance test without information about which ordering would win a disagreement. Equivalence remains unestablished.

**A single start determined the larger grid's gap against passive operation.** Passive passed 8/12 cases and each active policy passed 7/12. The difference was −8.33 percentage points, with a conditional 95% bootstrap interval of −16.67 to 0.00. Removing series 0, offset 504 gave a tie at 6/9 for each policy. Removing any other start left a one-case difference out of nine. The lost case involved a generator ramp violation. Four additional cases terminated before any policy could respond. All are retained.

**The largest observed improvement followed a change in the shared decision rule.** On 36 substations, the overload veto raised each DDDQN ordering from 4/15 to 10/15, a gain of 40 percentage points. The six gains came from three starts. Resampling those starts within their source series gave a central 95% interval of +13.33 to +66.67 points. Flipping signs by source series gave a two-sided p-value of 0.50. The bootstrap conditions on which two series were observed and can exclude zero even when the source-level test has very little resolution. These are descriptive results.

**The choice of targets mattered.** On 36 substations, all controllers passed two of three targets at every start. Leaving out one start always gave 8/12. Leaving out one target gave either 5/10 or 10/10. On 118 substations, the corresponding one-target deletion range for Ranker6 was 3/8 to 7/8. A larger study should sample more independently sourced operating profiles and a broader range of branch targets.

## Statistical methods

The final endpoint definitions and models were locked before the test. The uncertainty and deletion analyses were designed after inspecting the results. They are exploratory. No models were refitted, cases replaced or simulation outcomes regenerated for this analysis.

- **Analysis unit.** The final test has five starts on 36 substations and four on 118. Each grid has two public source series and three fixed branch targets. Repeated controllers share the same conditions. The 168 outage runs correspond to 27 distinct start–target pairs. All 56 no-outage controls passed under the guarded rule.
- **Paired effects.** For each target and start subtract the comparator's binary outcome from the controller's. Report wins, losses and 100 times the mean difference. The fixed comparison isolates ordering within each action family. Passive comparisons also change the intervention mechanism.
- **Conditional resampling.** Draw starts with replacement within each source series, preserving its observed number of starts. Always retain a start's three targets and all paired outcomes together. Enumerate every ordered draw with its multiplicity. This gives 108 possible draws on 36 substations and 16 on 118. Validation has 729 draws per grid. For M4, combine the split-specific distributions by taking all weighted test-minus-validation differences. This treats the separate blocks as independently resampled within each fixed source.
- **Intervals.** Use the inverse empirical cumulative distribution at 2.5% and 97.5%. Constant resamples are labelled explicitly. With four or five starts these intervals are coarse. They describe variation over the observed starts conditional on the source mix and target set. They do not quantify uncertainty about new networks, series, targets or external model training overlap.
- **Sign checks.** Sum paired differences within each source, then enumerate all sign assignments to nonzero sums. The two-sided p-value is the fraction with absolute summed difference at least as large as observed. This assumes independent, sign-symmetric block differences under the null. The start-level version uses the stronger assumption of independent starts despite their shared series. All-zero block sums are reported as tied. With two nonzero sources the minimum possible two-sided p-value is 0.50. No superiority or equivalence claim is based on these unadjusted checks.
- **Sensitivity.** Omit one start, one entire source or one target at a time and recompute the rate on all remaining pairs. Keep these results separate from primary scores. Exact deletion results and paired survival differences are in the JSON.
- **Other tracks.** Scaling seeds share validation windows. The two OPF proposals share one fixture. The language-model pilot repeats 20 authored cases, and built-in GB-PF agents share cases and dependent episode steps. Report observed counts and eligible economic quality separately. No pooled ranking or independent-trial confidence interval is justified across these tracks.

## Verification and regeneration

Run `python -m scripts.benchmark_tables` from the repository root to recompute the analysis and verify both generated files. Use `python -m scripts.benchmark_tables --write` to regenerate them. Run `python -m pytest -q tests/unit/test_benchmark_tables.py` for resampling and record checks.

The generator verifies the final, validation and scaling scores against the archived Grid2Op traces. It checks GB-PF baseline counts and economic summaries against the [baseline archive](../GB_PF_03_BASELINES.json). The OPF and historical Claude pilot use the [saved aggregate](../METRICS_V1.json). The two LLM panels use the [replay audit](../LLM_AUDIT.json). The generator does not rerun the OPF solvers or query a provider. The JSON includes SHA-256 digests of the input summaries after newline normalization.
