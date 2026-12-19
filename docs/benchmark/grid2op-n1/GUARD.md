# Forecast overload veto · paired results

The veto improved compliance on the historical outage panel. **No guarded controller exceeded passive compliance on that full panel.** Later validation produced a small Ranker6 advantage on 118 substations that depended on which starts were included.

[Protocol and exclusions](../../METHODOLOGY.md#evaluation-design) · [36 results](36/guard/summary.json) · [118 results](118/guard/summary.json) · [Validation](validation-v1/summary.json)

## Decision rule

Keep the original shortlist and original proposed command. Issue no action when both forecasts have zero trips, the no-action peak is at most 100% of rating, the selected peak exceeds 100% and the selected action reduces predicted generator errors. This narrow veto does not guarantee that the actual transition is clean. It can leave generator violations unresolved.

For each triggered trajectory, restart from the same initial state and apply the rule throughout. Verify the identical prefix and original proposal at the first veto. Replay issued actions from reset. Reuse an original trajectory only if the rule never triggers. The scorer checks the proposed command, actual states and veto evidence. Archived changes are sparse and require their matching originals.

## Historical development sweep

Counts show original → guarded. The 36-substation panel has 118 outage cases per policy. The 118-substation panel has 372. Each grid uses two starts. DDDQN rows reuse the earlier [exploratory rerun](dddqn/README.md).

| Grid | Policy | Compliant | Survived |
|---|---|---:|---:|
| 36 | Passive | 84 → 84 | 90 → 90 |
| 36 | Constraint24 | 72 → 84 | 86 → 99 |
| 36 | Ranker6 fixed | 79 → 84 | 88 → 98 |
| 36 | Ranker6 learned | 83 → 84 | 94 → 96 |
| 36 | PPO6 fixed | 82 → 84 | 94 → 94 |
| 36 | PPO6 learned | 82 → 84 | 99 → 101 |
| 36 | DDDQN6 fixed | 52 → 84 | 53 → 88 |
| 36 | DDDQN6 learned | 50 → 84 | 56 → 92 |
| 118 | Passive | 298 → 298 | 340 → 340 |
| 118 | Constraint24 | 211 → 298 | 336 → 341 |
| 118 | Ranker6 fixed | 283 → 298 | 335 → 339 |
| 118 | Ranker6 learned | 287 → 295 | 337 → 338 |

The new reruns cover 172 outages and one control. Including DDDQN, 247 outage and three control trajectories changed across 2,456 records. All 24 guarded controls passed. Every 36-substation policy passed exactly the same primary cases. With the additional voltage screen, Constraint24 passed 80/118 and the others 83/118. On 118 substations the learned ranker gained three cases and lost six against fixed ordering.

## Later validation windows

Each row covers 18 outage cases from six starts and three targets. Columns show original → guarded. No-outage controls are separate. These cases were used for validation and cannot serve as the final test.

| Grid | Policy | Compliant | Survived |
|---|---|---:|---:|
| 36 | Passive | 12 → 12 | 14 → 14 |
| 36 | Constraint24 | 12 → 12 | 15 → 15 |
| 36 | Ranker6 fixed | 12 → 12 | 15 → 15 |
| 36 | Ranker6 learned | 12 → 12 | 14 → 14 |
| 36 | PPO6 fixed | 12 → 12 | 13 → 13 |
| 36 | PPO6 learned | 10 → 12 | 15 → 15 |
| 36 | DDDQN6 fixed | 10 → 12 | 13 → 15 |
| 36 | DDDQN6 learned | 10 → 12 | 15 → 15 |
| 118 | Passive | 8 → 8 | 12 → 12 |
| 118 | Constraint24 | 6 → 9 | 9 → 12 |
| 118 | Ranker6 fixed | 8 → 10 | 9 → 12 |
| 118 | Ranker6 learned | 8 → 11 | 8 → 12 |

On 118 substations, learned Ranker6 gained one case and lost none against fixed order. Its three gains over passive came from two starts where passive failed without an outage. At the four starts where all guarded controls complied, every controller passed 8/12. All 36-substation guarded controls passed. These results do not establish a general learning advantage.

Validation records contain 216 outage and 72 control originals, plus only the triggered reruns. In the summary, case arrays contain guarded survival, compliance, voltage-screened compliance, original survival, original compliance and veto count. Control arrays contain original compliance, guarded compliance and veto count.
