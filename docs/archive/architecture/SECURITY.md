# Security architecture

Two separate protections. To report a vulnerability, see [SECURITY.md](../../../SECURITY.md).

## Physical-System Isolation

**Nothing in this project can send a command to a real energy asset.** It is simulation only.

- The simulator interface takes a network model and an action, and returns a result. It has no field for an endpoint, device or credential.
- The observation and action schemas have no device addresses.
- No control-system client library is a dependency.
- There is no market bidding.

PSS®E is used only as an offline study tool on synthetic cases. Any change that could reach a real system must be reviewed against this page.

## Agent Execution Sandbox

The experimental sandbox runs an untrusted agent in a fresh container. It passes in observation JSON and accepts action JSON. There are no host mounts and no network by default. Output and resources are limited, and private variables are excluded.

A networked run gets its own network and proxy, limited to named hosts. The proxy does not inspect what is sent to an allowed host, so scenario content could leave that way.

The opt-in Docker tests passed on a GitHub-hosted runner on 17 December 2026. They do not prove that every escape route is closed. Complete [runtime validation](../testing/RUNTIME_VALIDATION.md) before running untrusted agents, and keep holdouts, credentials and raw results elsewhere. See [ADR-019](adr/ADR-019-agent-execution-sandbox.md) and [ADR-020](adr/ADR-020-execution-hardening.md).
