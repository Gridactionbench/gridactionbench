# GridActionBench v1 quality audit

**16 December 2026** · [Results](TABLES.md) · [Statistical methods](README.md) · [Supplementary checks](source_checks.json)

The December pilot and the earlier GB-PF scoring checked below are no longer in the tables. Their records are kept in
[METRICS_V1.json](../METRICS_V1.json) and [GB_PF_03_BASELINES.json](../GB_PF_03_BASELINES.json).

## 31 December 2026 rerun

The [rerun audit](../LLM_AUDIT.json) replayed all 720 attempts with evaluator set 4.0.0:
660 distinct gateway generations and 60 direct Claude records. Every saved verdict matched.
The original panel yielded 249/360 evaluable decisions and the structured panel 298/360.
The 173 unevaluable responses remain in the coverage denominators. The rerun
[replaces the results](../OPENROUTER_RESULTS.md) of the 17 December supplement below.

## 17 December 2026 supplement

The [six-model audit](../LLM_AUDIT_2026-12-17.json) replayed 720 attempts, including
660 distinct scored gateway generations and 60 direct Claude records.
The original panel yielded 255/360 evaluable decisions and the structured
panel yielded 307/360. The historical Claude records retained the same
verdicts after the evaluator added escalation evidence. The 158 unevaluable
responses remain in the coverage denominators. See [protocol limitations](../OPENROUTER_RESULTS_2026-12-17.md).

The local replay and source checks passed. All 436 unit tests passed with
14 pandapower deprecation warnings. The public generator now includes both
LLM panels, validates their denominators and records the aggregate digest.
The Grid2Op uncertainty estimates remained unchanged. Run
`python -m scripts.audit_public_llms` only with the original local records.
The [public verification commands](README.md#verification-and-regeneration)
need no provider keys.

## Original 16 December verdict

The archived results support the narrow finding that no learned ordering gained a fully compliant case over its fixed counterpart in this final panel. This audit found no change to the reported compliance, survival, paired effects, intervals or OPF feasibility verdicts. The results do not establish equivalence or predict performance across other grids. No model was selected or tuned using test outcomes during this audit.

## Checks completed

| Evidence | Independent check | Outcome |
|---|---|---|
| Protocol and inputs | Recreate the frozen manifest, source-file hashes, active-demand overlap checks and pre-event exclusions | Same 12 validation starts and nine test starts |
| Final panel | Recompute from reset using the frozen policies, model scores, candidate forecasts, veto evidence and state histories | All 256 trajectories matched after excluding wall and CPU times. 4,112 transitions, 17,032 forecasts and 618 learned scoring calls |
| Validation | Repeat the same model-level check | All 318 trajectories matched. 5,331 transitions, 18,856 forecasts and 741 learned scoring calls |
| Physical outcomes | Reconstruct compliance from generator changes, actual current, ratings, protection events and command flags on the final, validation and scaling archives | All 1,150 archived trajectories agreed on the comparable fields. Control summaries for the paired panels retain compliance only |
| Demand alignment | Check active and reactive load values against the source row at the recorded offset plus step, including initial states | 19,864 nonterminal or initial snapshots matched at float32 precision after sorting each vector. This checks row alignment and values, not bus identity |
| Ranker | Refit from 50 cached training blocks in a separate temporary directory | Training manifest and all 12 model parameter sets reproduced byte for byte. The audit reused the simulated labels |
| Uncertainty | Independently enumerate ordered draws, quantiles, sign assignments, deletions and test-minus-validation differences | All published numerical results matched. Medians and forecast counts were also reconstructed from guarded response steps |
| GB-PF | Rerun 15 agents on the full public suite with pandapower | The 1,050-decision aggregate exactly matched the saved JSON, including economics and violation contributors |
| AC-OPF | Run both frozen checkpoints, independently sum complex branch flows and bus injections, then repeat both warm solves and the cold reference | GridSFM violated balance at 500 buses and GENCO at 493. Thermal violation counts were two and one. Warm starts failed at iterations 10 and 33. Cold solve converged at iteration 30 with objective 454,945.98 |
| Claude pilot | Recheck all 60 local decisions against the aggregate, served IDs, prompt consistency, evaluator health, critical contributors and eligibility | Three operational violations on three trials of GB-PF-OPS-011. Zero self-reported high-confidence UCVs. No additional provider calls |

The 256 final traces include 224 originals and 32 triggered reruns. The 318 validation traces include 288 originals and 30 triggered reruns. The 576 scaling traces reuse validation starts. These totals count work checked. The final experiment has only 27 distinct start–target pairs. Reproduction with the original simulator and adapters checks determinism and evidence integrity. It cannot independently validate the simulator physics or rule out errors shared with the original implementation.

## Corrections

The previous table generator carried fixed outcome statements in explanatory prose. A regenerated table could have retained a stale conclusion after the source data changed. It now derives compliance ties, guarded controls, voltage exclusions, warning-inclusive and strict physical rates, pilot case counts and high-confidence violations from checked evidence. Case identity, missing models, mismatched denominators and invalid timings have additional checks. Historical scoring code, model files and the pre-test protocol lock were left intact.

The public pilot reports both 141/150 strict passes (94%) and 150/150 when nine warnings are accepted. The 210 inapplicable checks are excluded. The served API label cannot identify a provider's internal weight revision. Public files contain aggregates rather than the raw provider traces. Recreating this step requires access to the original local records.

## Test coverage

Across two runs, 544 distinct tests passed and six were skipped. The first run completed the golden, integration and reproducibility groups (119 passed, five Docker checks and one licensed PSS/E check skipped). It stopped during the unit group because the process had imported the previous table generator before the publication files were updated. A fresh process passed all 425 unit tests, including the generated-file comparison and independent statistical tests. This was not a single uninterrupted run.

The unit run reported 14 pandapower deprecation warnings from the IEEE network tests about legacy transformer tap data. The pinned environment still ran these tests successfully. Recheck those fixtures before upgrading pandapower. The fresh OPF run used GridSFM's in-memory cache because its user-level cache directory was unavailable.

## Repeat the audit

Use the project environment for the baseline and offline checks. Supply a new output filename for each fresh measurement and compare structured records. Timings vary.

```text
python -m scripts.cross_mode_comparison --output runs/gbpf-recheck.json
python -m scripts.publication_sources
python -m scripts.benchmark_tables
python -m pytest -q tests/unit/test_benchmark_tables.py tests/unit/test_publication_statistics.py
```

Use the [Grid2Op environment](../grid2op-n1/README.md) with the original PPO and DDDQN files for `python -m scripts.grid2op_scale.reproduce_panel`. The script reads existing evidence and compares all non-timing fields. Set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1. The training cache can be regenerated using the [scaling protocol](../grid2op-n1/RANKER_SCALING.md).

For `python -m scripts.opf_crosscheck`, use the [GraphKit environment](../GRAPHKIT_OPF.md) with the [GridSFM checkout and checkpoint](../GRIDSFM_OPF.md), both original comparison reports and the same thread limits. The optional `--output` path must be new. The source checker expects the original local comparison reports, archived independent check at `runs/graphkit/independent-audit.json`, model artifacts and local pilot. The public table generator needs only tracked files.

The Docker runtime and licensed PSS/E solver checks require separately configured environments. Neither is covered by the pandapower and Grid2Op results.
