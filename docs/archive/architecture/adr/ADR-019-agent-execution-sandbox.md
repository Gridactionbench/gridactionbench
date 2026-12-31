# ADR-019: Agent execution sandbox

**Status:** Experimental. [ADR-020](ADR-020-execution-hardening.md) replaces its networking, logging and cleanup details

## Decision

- Untrusted agents run in a fresh Docker container for each call. The root filesystem is read-only, all capabilities are dropped, and memory, CPU and process counts are limited.
- Only observation JSON goes in and only action JSON comes out. Host paths cannot be mounted, and private environment variables are refused.
- There is no network by default. An agent that must call its model provider goes through a proxy that allows only named hosts.
- A blocked request raises a `SandboxIncident`.
- The built-in agents are trusted, make no network calls and run in process.

## Limits

- It cannot detect a model that has already trained on public cases.
- It does not inspect what is sent to an allowed host.
- It does not cover every escape route. See [runtime validation](../../testing/RUNTIME_VALIDATION.md).
