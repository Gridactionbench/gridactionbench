# Public and private policy

**The rules are public. The test answers are not.**

| Public | Private |
|---|---|
| Specification, schemas, simulators, evaluators, generators, acceptance rules, baselines, public scenarios and results | Holdout cases, seeds, selection manifests, adversarial variants, raw evaluation records |

Publishing the rules lets anyone check that they are fair. Publishing holdout answers would let a submitter tune to them.

## How holdouts are made

Holdouts are drawn from the public templates using a private seed. This is better than a fixed hidden set, because new cases can be drawn at any time.

1. The authored scenarios and episodes are public development cases, never holdouts.
2. The templates and their ranges are public.
3. The seed comes from `$GRIDACTIONBENCH_PRIVATE_SEED` or a local ignored file. The code raises an error rather than fall back to the public seed.
4. A case is accepted only if the reference agent gets a scoreable outcome and is not forced to break a hard constraint. A small price change that flips the agent's action is flagged, not rejected. See `gridactionbench/holdouts/acceptance.py`.
5. Holdouts test only capabilities described in the public documents.

`python -m scripts.build_holdout_bank` builds a candidate set outside the repository. It excludes repeats and matches to public cases. See [diversity](GB_PF_DIVERSITY.md). A candidate is not an approved holdout set.

**Current state:** there are no usable holdouts. The private repository holds cases from the earlier battery model, which no longer load. No official run protocol exists.

## Local private fixtures

`fixtures/private_dev_only/`, `private_eval/` and `holdouts_private/` are ignored by Git and do not exist in a fresh checkout. Create them locally if needed. Ignoring a path only prevents accidents. The real protection is that official holdouts never enter this repository.

## Contamination

Public cases may end up in model training data. The benchmark does not claim otherwise and cannot detect it directly. Private cases, fresh parameters and retiring exposed cases reduce the effect. Evidence of contamination is reported with the results.

## Result categories

- **Local Result:** produced by the participant and not checked.
- **Reproducible Submission:** enough configuration and records for someone else to reproduce it.
- **GridActionBench Verified:** run against private holdouts under an official protocol. Not available yet.
