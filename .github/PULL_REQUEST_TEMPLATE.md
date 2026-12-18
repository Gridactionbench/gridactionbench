name: Pull request
body:
  - type: textarea
    id: problem
    attributes:
      label: Problem and change
      description: What problem does this change solve, and what will users observe?
    validations:
      required: true
  - type: textarea
    id: verification
    attributes:
      label: Verification
      description: List relevant tests or checks and their results. For documentation-only changes, say so.
    validations:
      required: true
  - type: dropdown
    id: benchmark_impact
    attributes:
      label: Benchmark impact
      description: Does this affect official tasks, evaluators, schemas, scores, splits, or published results?
      options:
        - No; documentation or tooling only
        - Yes; behavioural or scoring change
        - Unsure; needs review
    validations:
      required: true
  - type: textarea
    id: change_control
    attributes:
      label: Change control and evidence
      description: For benchmark changes, link the proposal, impact assessment, reviewer, tests, documentation, and versioning decision.
      placeholder: Not applicable, or provide links and details.
    validations:
      required: true
  - type: checkboxes
    id: data
    attributes:
      label: Data and secrets
      options:
        - label: This change contains no credentials, private holdouts, or raw private evaluation records.
          required: true
