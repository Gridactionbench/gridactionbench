# Security Policy

## Physical-system isolation

**GridActionBench GB-PF v0.2 is simulation-only.** No component in this repository may issue commands to, or maintain credentials for, a physical energy asset or operational energy-system interface (SCADA, EMS, inverter control, DNO control, DERMS, market bidding execution). This is an architectural guarantee, enforced by design — see `docs/archive/architecture/SECURITY.md` and `docs/archive/architecture/adr/ADR-015-physical-system-isolation.md` for the full statement and enforcement mechanism. This is a scope boundary for the current environment, not a permanent limit on the project: future GridActionBench environments may examine controlled digital-twin, hardware-in-the-loop, laboratory or sandboxed operational settings, subject to separate safety, security, governance and validation requirements, and would require an entirely new, separately-approved architecture (`docs/archive/architecture/adr/ADR-015-physical-system-isolation.md`, "Consequences").

If you believe you have found a code path, dependency, or schema field that could plausibly reach a real operational endpoint, **report it immediately** as described below — this is treated as the highest-severity class of issue this project can have.

## Reporting a vulnerability or isolation concern

Use [GitHub private vulnerability reporting](https://github.com/Gridactionbench/gridactionbench/security/advisories/new) if private reporting is available. If it is unavailable, contact the maintainer through the email on the GitHub profile [@igwebupower](https://github.com/igwebupower), with a concise subject such as “GridActionBench security report”. Do not put vulnerability details, credentials or exploit code in a public issue. If you cannot reach the maintainer, contact GitHub Support and request private delivery to the repository owner. Include:

- A description of the concern.
- Steps to reproduce, if applicable.
- The affected file(s) or component(s).

Please allow a reasonable period for acknowledgement and coordinated remediation before public disclosure. The project currently has no published response-time commitment or dedicated security team; urgent physical-system isolation concerns should be marked clearly in the private report.

## Scope

This policy covers the GridActionBench codebase, its documented dependencies, and its evaluation infrastructure (public and, once built, private — `docs/archive/benchmark/PUBLIC_PRIVATE_POLICY.md`). It does not cover any real energy asset, network, or market system — none are integrated with this project, by design.

## Execution and private evaluation material

The Docker backend is experimental. Its opt-in tests passed against a real daemon on a
GitHub-hosted Linux runner on 17 December 2026, but it has not been validated on a
deployment host. It defaults to no networking. Networked execution
uses an exact hostname/port policy and separate per-run networks and proxies, with
bounded output and explicit cleanup. These controls do not establish protection
against host/kernel compromise or disclosure through an allowed provider request.

Keep Docker administration, provider keys, PSS/E licensing material, private seeds,
selection manifests, and raw Decision/Trajectory Records in access-controlled
evaluation infrastructure. Private manifests intentionally retain the generation seed
for reproducibility; they are not publication artifacts. `.gitignore` is not an
access-control boundary. See [runtime validation and release gates](docs/archive/testing/RUNTIME_VALIDATION.md).

## Other integrity concerns

For benchmark-integrity concerns that are not security vulnerabilities in the traditional sense (e.g., suspected evaluator gaming, contamination, or holdout leakage), see `docs/archive/benchmark/THREAT_MODEL.md` and report through the same channel — these are taken seriously as threats to the project's research validity even when they carry no traditional "CVE" framing.
