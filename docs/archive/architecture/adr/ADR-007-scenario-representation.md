# ADR-007: Scenario representation

**Status:** In use

Each authored scenario is one YAML file, so reviewers can read and compare it without reading code. Templates generate concrete scenarios. Runners and evaluators only ever see concrete scenarios. The schema is checked at load time.
