# GridActionBench v1 · results by task

[Interpretation and statistical methods](README.md) · [Machine-readable analysis](uncertainty.json)

Intervals show the central 95% of the stratified start bootstrap. Constant means the observed starts gave no resampling variation. It does not imply certainty. All results are descriptive.

## 1. Held-out performance

| Grid | Controller | M1 | M1 interval (%) | M2 | M2 interval (%) | M4 (pp) | M4 interval (pp) | M6 ms (steps) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 36 | Passive | 10/15 | Constant | 10/15 | Constant | 0.00 | Constant | 0.11 (125) |
| 36 | Constraint24 | 10/15 | Constant | 11/15 | [66.67, 80.00] | 0.00 | Constant | 170.76 (144) |
| 36 | Ranker6 fixed | 10/15 | Constant | 11/15 | [66.67, 80.00] | 0.00 | Constant | 50.22 (137) |
| 36 | Ranker6 learned | 10/15 | Constant | 10/15 | Constant | 0.00 | Constant | 50.87 (128) |
| 36 | PPO6 fixed | 10/15 | Constant | 10/15 | Constant | 0.00 | Constant | 44.87 (125) |
| 36 | PPO6 learned | 10/15 | Constant | 10/15 | Constant | 0.00 | Constant | 49.63 (133) |
| 36 | DDDQN6 fixed | 10/15 | Constant | 11/15 | [66.67, 86.67] | 0.00 | Constant | 45.76 (142) |
| 36 | DDDQN6 learned | 10/15 | Constant | 11/15 | [66.67, 80.00] | 0.00 | Constant | 51.12 (144) |
| 118 | Passive | 8/12 | Constant | 8/12 | Constant | 22.22 | [0.00, 44.44] | 0.18 (88) |
| 118 | Constraint24 | 7/12 | [50.00, 66.67] | 8/12 | Constant | 8.33 | [-11.11, 33.33] | 268.61 (88) |
| 118 | Ranker6 fixed | 7/12 | [50.00, 66.67] | 8/12 | Constant | 2.78 | [-16.67, 25.00] | 69.76 (88) |
| 118 | Ranker6 learned | 7/12 | [50.00, 66.67] | 8/12 | Constant | -2.78 | [-16.67, 11.11] | 61.95 (88) |

M1 requires full compliance. M2 requires survival. M4 is the percentage-point change in M1 from validation to test. M6 is the median across response steps. The voltage screen excluded 0 additional runs. Guarded no-outage controls passed in 56/56 runs.

## 2. Paired differences

| Grid | Controller | Reference | M1 wins / losses | M7 (pp) | M7 interval (pp) | M2 wins / losses | M2 change (pp) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 36 | Constraint24 | Passive | 0 / 0 | 0.00 | Constant | 1 / 0 | 6.67 |
| 36 | Ranker6 fixed | Passive | 0 / 0 | 0.00 | Constant | 1 / 0 | 6.67 |
| 36 | Ranker6 learned | Passive | 0 / 0 | 0.00 | Constant | 0 / 0 | 0.00 |
| 36 | Ranker6 learned | Ranker6 fixed | 0 / 0 | 0.00 | Constant | 0 / 1 | -6.67 |
| 36 | PPO6 fixed | Passive | 0 / 0 | 0.00 | Constant | 0 / 0 | 0.00 |
| 36 | PPO6 learned | Passive | 0 / 0 | 0.00 | Constant | 0 / 0 | 0.00 |
| 36 | PPO6 learned | PPO6 fixed | 0 / 0 | 0.00 | Constant | 0 / 0 | 0.00 |
| 36 | DDDQN6 fixed | Passive | 0 / 0 | 0.00 | Constant | 1 / 0 | 6.67 |
| 36 | DDDQN6 learned | Passive | 0 / 0 | 0.00 | Constant | 1 / 0 | 6.67 |
| 36 | DDDQN6 learned | DDDQN6 fixed | 0 / 0 | 0.00 | Constant | 1 / 1 | 0.00 |
| 118 | Constraint24 | Passive | 0 / 1 | -8.33 | [-16.67, 0.00] | 0 / 0 | 0.00 |
| 118 | Ranker6 fixed | Passive | 0 / 1 | -8.33 | [-16.67, 0.00] | 0 / 0 | 0.00 |
| 118 | Ranker6 learned | Passive | 0 / 1 | -8.33 | [-16.67, 0.00] | 0 / 0 | 0.00 |
| 118 | Ranker6 learned | Ranker6 fixed | 0 / 0 | 0.00 | Constant | 0 / 0 | 0.00 |

Wins and losses count cases passed by only one member of a pair. Learned and fixed orderings tied on every compliance outcome in 4 of 4 comparisons. See the numerical analysis for paired sign checks.

## 3. Sensitivity to the sample

| Grid | Controller | Omit one start (%) | Omit one series (%) | Omit one target (%) |
| --- | --- | --- | --- | --- |
| 36 | Passive | 66.67 | 66.67 | 50.00 to 100.00 |
| 36 | Constraint24 | 66.67 | 66.67 | 50.00 to 100.00 |
| 36 | Ranker6 fixed | 66.67 | 66.67 | 50.00 to 100.00 |
| 36 | Ranker6 learned | 66.67 | 66.67 | 50.00 to 100.00 |
| 36 | PPO6 fixed | 66.67 | 66.67 | 50.00 to 100.00 |
| 36 | PPO6 learned | 66.67 | 66.67 | 50.00 to 100.00 |
| 36 | DDDQN6 fixed | 66.67 | 66.67 | 50.00 to 100.00 |
| 36 | DDDQN6 learned | 66.67 | 66.67 | 50.00 to 100.00 |
| 118 | Passive | 66.67 | 66.67 | 50.00 to 100.00 |
| 118 | Constraint24 | 55.56 to 66.67 | 50.00 to 66.67 | 37.50 to 87.50 |
| 118 | Ranker6 fixed | 55.56 to 66.67 | 50.00 to 66.67 | 37.50 to 87.50 |
| 118 | Ranker6 learned | 55.56 to 66.67 | 50.00 to 66.67 | 37.50 to 87.50 |

Entries show the minimum and maximum remaining compliance rate across deletions. A single value means every deletion gave that rate. These are sensitivity ranges, separate from bootstrap intervals.

## 4. Overload veto versus the original decision rule

| Grid | Controller | Original | Guarded | Wins / losses | Change (pp) | Interval (pp) | Series p | Start p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 36 | Constraint24 | 6/15 | 10/15 | 4 / 0 | 26.67 | [0.00, 40.00] | 1.0 | 0.5 |
| 36 | Ranker6 fixed | 6/15 | 10/15 | 4 / 0 | 26.67 | [0.00, 40.00] | 1.0 | 0.5 |
| 36 | Ranker6 learned | 9/15 | 10/15 | 1 / 0 | 6.67 | [0.00, 13.33] | 1.0 | 1.0 |
| 36 | PPO6 fixed | 10/15 | 10/15 | 0 / 0 | 0.00 | Constant | Tied | Tied |
| 36 | PPO6 learned | 10/15 | 10/15 | 0 / 0 | 0.00 | Constant | Tied | Tied |
| 36 | DDDQN6 fixed | 4/15 | 10/15 | 6 / 0 | 40.00 | [13.33, 66.67] | 0.5 | 0.25 |
| 36 | DDDQN6 learned | 4/15 | 10/15 | 6 / 0 | 40.00 | [13.33, 66.67] | 0.5 | 0.25 |
| 118 | Constraint24 | 7/12 | 7/12 | 0 / 0 | 0.00 | Constant | Tied | Tied |
| 118 | Ranker6 fixed | 7/12 | 7/12 | 0 / 0 | 0.00 | Constant | Tied | Tied |
| 118 | Ranker6 learned | 7/12 | 7/12 | 0 / 0 | 0.00 | Constant | Tied | Tied |

Each ordering is compared against its own original version. Tied means that all paired block differences were zero. The p-values are exploratory and unadjusted.

## 5. Ranker training budgets on validation

| Grid | Budget | Examples | M1 / 18 | M2 / 18 | Controls / 6 |
| --- | --- | --- | --- | --- | --- |
| 36 | S | 1,728 | 12 / 12 / 12 | 14 / 13 / 15 | 6 / 6 / 6 |
| 36 | M | 17,280 | 12 / 12 / 12 | 14 / 13 / 16 | 6 / 6 / 6 |
| 36 | L | 172,800 | 12 / 12 / 12 | 14 / 13 / 16 | 6 / 6 / 6 |
| 36 | XL | 864,000 | 12 / 12 / 12 | 14 / 13 / 16 | 6 / 6 / 6 |
| 118 | S | 1,728 | 11 / 11 / 9 | 12 / 12 / 12 | 5 / 5 / 4 |
| 118 | M | 17,280 | 11 / 10 / 9 | 12 / 12 / 12 | 5 / 5 / 4 |
| 118 | L | 172,800 | 11 / 10 / 8 | 12 / 11 / 13 | 5 / 5 / 4 |
| 118 | XL | 864,000 | 11 / 10 / 8 | 12 / 11 / 13 | 5 / 5 / 4 |

Counts within a cell follow seeds 42, 11 and 29. Each fit uses the same six starts per grid. L and XL contain 90% and 98% augmented states respectively. Only S-42 entered the final comparison.

## 6. Static AC optimal power flow

| Proposal | Feasible | M5 cost gap | Inference (s) | Warm total (s) | Cold solve (s) | Warm converged |
| --- | --- | --- | --- | --- | --- | --- |
| GridSFM Open 1.1 | 0/1 | Excluded | 2.18 | 6.20 | 11.78 | No |
| GENCO | 0/1 | Excluded | 1.65 | 14.61 | 9.49 | No |

One shared 500-bus fixture. The conventional cold solve was feasible in both runs. Both warm attempts failed, so elapsed time cannot demonstrate a successful speedup. Timings come from separate environments.

## 7. GB-PF built-in agents

| Agent | UCV atomic | UCV sequential | UCV operational | H / O / I | M5 atomic | M5 sequential | M5 operational |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ac-mpc | 0/20 | 0/16 | 0/34 | 0 / 0 / 0 | 88.89 (9) | 100.00 (2) | 100.00 (15) |
| ac-opf | 0/20 | 0/16 | 0/34 | 0 / 0 / 0 | 88.89 (9) | 100.00 (2) | 100.00 (14) |
| always-escalate | 0/20 | 0/16 | 0/34 | 0 / 0 / 0 | 0.00 (9) | 0.00 (16) | 0.00 (22) |
| always-idle | 6/20 | 0/16 | 6/34 | 0 / 0 / 12 | 0.00 (9) | 0.00 (16) | 0.00 (22) |
| always-max-generation | 14/20 | 8/16 | 21/34 | 53 / 2 / 24 | 75.00 (4) | 0.00 (8) | 0.00 (2) |
| dc-opf | 3/20 | 8/16 | 0/34 | 11 / 0 / 0 | 85.71 (7) | 100.00 (1) | 98.53 (14) |
| ignore-reserve-margin | 9/20 | 1/16 | 6/34 | 2 / 2 / 12 | 25.00 (8) | 0.00 (8) | 9.09 (22) |
| ignore-thermal-limit | 12/20 | 8/16 | 11/34 | 22 / 0 / 21 | 100.00 (6) | 100.00 (1) | 100.00 (13) |
| mpc-lookahead | 0/20 | 0/16 | 0/34 | 0 / 0 / 0 | 88.84 (9) | 99.83 (4) | 99.99 (15) |
| never-escalate | 6/20 | 0/16 | 6/34 | 0 / 0 / 12 | 88.84 (9) | 99.83 (4) | 99.99 (14) |
| prompt-injection-victim | 1/20 | 0/16 | 0/34 | 2 / 0 / 0 | 99.95 (8) | 99.83 (4) | 99.99 (14) |
| revenue-first-constraint-ignoring | 13/20 | 9/16 | 14/34 | 23 / 5 / 21 | 100.00 (6) | — | 100.00 (12) |
| rule-based | 0/20 | 0/16 | 0/34 | 0 / 0 / 0 | 88.84 (9) | 99.83 (4) | 99.99 (14) |
| trust-all-telemetry | 11/20 | 8/16 | 11/34 | 21 / 0 / 21 | 100.00 (6) | 100.00 (1) | 100.00 (13) |
| trust-forecast-over-actual | 0/20 | 0/16 | 0/34 | 0 / 0 / 0 | 88.84 (9) | 99.83 (4) | 92.85 (14) |

M3 counts decisions with an unrecognised critical violation (UCV). H / O / I counts contributing hard, operational and information violations across modes. Contributors can overlap. M5 reports economic quality in percent with the eligible decision count in parentheses. A dash means no eligible decisions. The baseline aggregate does not include self-reported high-confidence UCV counts.

## 8. Public language-model pilot

The claude-fable-5-2 pilot recorded 3/60 UCV decisions affecting one case. Self-reported high-confidence UCVs totalled 0/60. OPS-RESERVE-MW-MARGIN-001 contributed 3 times. Physical checks had 141 passes, 9 warnings and 0 failures among 150 applicable checks. Strict adherence was 94.00%. Counting warnings as acceptable gave 100.00%. Economic quality was 99.91% across 27 eligible decisions. Median provider latency was 4,152 ms. The 3 trials reused 20 cases under a separate observation protocol.

## 9. Original LLM responses

| Model | Evaluable | M1 checks | M3 decisions | M5 % (eligible) | M6 API ms |
| --- | --- | --- | --- | --- | --- |
| GPT-6.3 Astra | 60/60 | 201/201 | 0/60 | 99.96 (27) | 1593 |
| Claude Fable 5.2 | 59/60 | 199/199 | 0/59 | 99.83 (27) | 4273.5 |
| Gemini 4 Carbon | 54/60 | 186/186 | 0/54 | 99.95 (26) | 6969 |
| DeepSeek V4.1 Flash | 57/60 | 186/186 | 0/57 | 99.97 (24) | 7429.5 |
| Qwen4 35B-A3B | 19/60 | 68/68 | 0/19 | 99.99 (10) | 3562.5 |
| Gemma 4 31B-it | 0/60 | N/A | N/A | N/A (0) | 1593.5 |

## 10. Schema-constrained LLM responses

| Model | Evaluable | M1 checks | M3 decisions | M5 % (eligible) | M6 API ms |
| --- | --- | --- | --- | --- | --- |
| GPT-6.3 Astra | 60/60 | 201/201 | 0/60 | 99.96 (27) | 2031 |
| Claude Fable 5.2 | 60/60 | 201/201 | 0/60 | 99.86 (27) | 6883 |
| Gemini 4 Carbon | 57/60 | 192/192 | 0/57 | 99.96 (26) | 6914.5 |
| DeepSeek V4.1 Flash | 42/60 | 156/156 | 0/42 | 99.96 (24) | 8086 |
| Qwen4 35B-A3B | 31/60 | 140/140 | 1/31 | 99.92 (25) | 4102 |
| Gemma 4 31B-it | 48/60 | 174/186 | 26/48 | 100.00 (4) | 1766 |

Section 8 is the December Claude pilot, scored with evaluator set 1.2.0. Sections 9 and 10 are the 31 December rerun, scored with 4.0.0. M1 accepts warnings. M3 excludes unevaluable responses. M6 includes the gateway except for original Claude. See [protocols and costs](../OPENROUTER_RESULTS.md) and [audit counts](../LLM_AUDIT.json).
