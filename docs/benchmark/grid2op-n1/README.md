# Single-line outage response on two Grid2Op networks

The [final temporal test](test-v1/README.md) reports all nine previously reserved starts.

See the [paired follow-up](GUARD.md) for the overload veto and later validation windows. The results below retain the original rule.

The [Ranker6 scaling study](RANKER_SCALING.md) compares four training budgets and three random seeds on those validation windows.

[All results and decision costs](RESULTS.md) | [36-substation evidence](36/summary.json) | [118-substation evidence](118/summary.json)

[Quality audit and DDDQN follow-up](dddqn/README.md) covers a separate
paired experiment and an exploratory change to the decision rule.

## Findings

**No active policy exceeded passive full-run compliance on either grid.**
On 36 substations learned PPO6 survived 99/118 cases versus 90/118 for
passive operation. It survived ten cases that passive lost and lost one
that passive survived. It complied throughout 82/118 versus 84/118 for
passive. Its fixed ordering also complied in 82 and survived 94.

On 118 substations, passive operation survived 340/372 and complied in
298/372. Learned Ranker6 survived 337 and complied in 287. It improved
compliance in six pairs and lost it in 17. Constraint24 violated a limit
in one of its two no-outage controls. Of its 161 noncompliant outage
runs, 26 had a compliant matched control.

The 490 line/start combinations include two immediate terminal failures
on the smaller network and 19 on the larger one. These occurred before
any controller could intervene. They remain in the denominators. No
outage run ended with the targeted line back in service. Resuming
compliant operation and reconnecting the line are separate outcomes.

All 2,196 outage runs and 20 controls were replayed from recorded actions.
This verifies trajectories under the pinned simulator. The follow-up
checked all 793 learned PPO calls in these traces, including 14 control
calls. Native TensorFlow reproduced all six candidates in order on every
call. Maximum absolute differences were below 0.000336 for logits and
0.00000322 for probabilities. Use the earlier [parity procedure](../grid2op-scale/expanded/README.md#native-ppo-check)
with `--n1` added to both parity commands.

## Design

The sweep covers each Grid2Op branch ID once per source series, including
transformers represented as lines. There are 59 IDs on the smaller grid and
186 on the larger grid. We use offset zero in each of the two public series
per grid from the [expanded evaluation](../grid2op-scale/expanded/README.md).
We checked the passive baselines before the sweep. All four stayed within
the primary limits. These four starts are a small sample of operating states.
The results describe simulator behavior under a single initiating outage.
They do not certify network security or establish performance on unseen data.

At each start, every policy begins from a copy of the same seeded reset.
Steps 1-6 are passive. On step 7 the agent again does nothing and the
opponent disconnects the specified branch for three steps. We verify the
actual target and duration, including on terminal steps. Every surviving
state during the attack must show that branch disconnected. Every policy
receives the same step-7 outcome. The first possible response is at step 8.
The attack ends before step 10 without automatic reconnection. The horizon
ends at step 18, leaving at most eleven five-minute response steps.
A no-outage control follows the identical decision schedule for every
policy and start.

We use the same simulator gate and candidate sets as the earlier study.
Constraint24 screens up to 24 topology candidates. Ranker6 and PPO6
compare learned and fixed ordering within each family using up to six.
PPO6 applies only to the smaller grid. None explicitly prioritizes repairing
the outaged line. The complete traces include forecasts, candidate rankings,
commands, line status, trips, voltages, generation, loads and timing.

## Reading the tables

- Survival means reaching the end. Compliance also requires no overload,
  protection trip, illegal or ambiguous command, generator capacity violation
  or dispatchable ramp violation at any step. The additional voltage screen
  checks energized line ends against 0.90-1.10 per unit.
- Gains and losses count paired outcomes against passive operation on the
  same line and start. A gain means only the row policy passed. A loss means
  only passive passed. Survival gains can occur after a violation that already
  prevents full-run compliance.
- Outage-only and control-only violations compare a policy to its own
  no-outage run. Each control is reused for every line at that start.
  These comparisons are descriptive and are not independent trials.
- Trip counts use simulator protection disconnections. Multiple trips can
  occur together or across steps and do not establish a causal cascade.
  A terminal backend failure alone is not counted as a trip.
- Recovery requires a violation during steps 7-9 followed by two consecutive
  clean steps from step 10 onward. Stayed clean requires no later violation.
  Restored counts runs ending with the targeted branch connected.
- Forecast calls are totals. Decision latency covers policy computation
  on steps 8 onward, including simulated candidates and excluding the real
  step. Four workers shared the machine. Timings vary with hardware and load.

## Reproduction

The standard-library verifier reads the compressed JSON lines, checks
the complete panel and recomputes scores and hashes. Each archive groups
up to 16 consecutive targets for one series. Target -1 is the control.
The manifest embeds the earlier protocol for environment and code provenance.
This sweep uses only offset zero, the outer policy list and the single-line
schedule described above. Use Python 3.11 or later from the repository root.

```powershell
python -m scripts.grid2op_scale.contingency_report 36 docs/benchmark/grid2op-n1/36
python -m scripts.grid2op_scale.contingency_report 118 docs/benchmark/grid2op-n1/118
python -m scripts.grid2op_scale.contingency_tables
```

For action replay, use the [pinned simulator environment](../grid2op-case14/README.md#replay)
as $python and fresh output paths. No weights are needed for replay.
The optional generation commands download the pinned PPO files and rerun
policy decisions. Regenerated timing and archive hashes will vary.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
foreach ($n in 36,118) {
  & $python -m scripts.grid2op_scale.contingency_report $n docs/benchmark/grid2op-n1/$n --unpack runs/grid2op/unpacked-$n
  & $python -m scripts.grid2op_scale.contingency replay $n runs/grid2op/unpacked-$n
}
& $python -m scripts.grid2op_scale.ppo
foreach ($n in 36,118) {
  & $python -m scripts.grid2op_scale.contingency run $n runs/grid2op/new-$n
  & $python -m scripts.grid2op_scale.contingency_report $n runs/grid2op/archive-$n --pack runs/grid2op/new-$n
}
```
