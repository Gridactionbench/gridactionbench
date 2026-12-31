# ADR-020: Failure handling and execution hardening

**Status:** Implemented

## Decision

- Reject non-finite numbers and unknown action targets before simulation.
- A solve counts only if the call succeeded and it converged. Values are never read from a failed solve.
- `evaluation_status` separates agent errors, invalid actions and simulation errors. Unscoreable runs do not advance an episode or earn economic value. A solver error is never counted as an agent violation.
- Limit Docker output, run agents as an unprivileged user and remove every container and network on exit.
- Give each networked run its own network and proxy. Allow only exact hostnames on port 443, and deny private addresses.

## Limits

These controls assume a trusted Docker host, daemon and proxy image. PSS®E has not been validated on a licensed installation.
