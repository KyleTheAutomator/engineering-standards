# Architecture and runtime behavior

## ARCH-001 — Keep boundaries explicit

Start with a simple program or modular monolith. Isolate business logic from transport, presentation,
configuration, storage and system integrations. Keep modules cohesive and interfaces narrow. Avoid
cycles and global mutable state. Prefer composition, explicit constructor or parameter injection,
immutable data, clear ownership, validated transitions and bounded caches with invalidation rules.
Apply SOLID pragmatically. Document significant choices and alternatives in ADRs.

Get owner approval before introducing major frameworks, database engines, ORMs, cloud platforms,
microservices, brokers, event sourcing, CQRS, service meshes, plugin architectures, distributed state
or major restructuring. Verify boundaries and permissions during design review.

## ARCH-002 — Bound concurrency

Prefer synchronous execution when sufficient. Justify async I/O and CPU parallelism. Limit workers,
queues and memory. Define cancellation, deadlines, shutdown and cleanup. Avoid locks across suspension
points. Document synchronization invariants. Test races, cancellation and failure under load.

## ARCH-003 — Configure predictably

Precedence, highest first, is CLI arguments, environment, user configuration, system configuration
and built-in defaults. Use TOML for human settings, JSON for interchange, YAML for infrastructure.
Honor XDG config, data, state, cache and runtime directories on Linux. Handle secrets separately.
Use simple files for small data, SQLite for embedded relations, PostgreSQL for services and native
caches first. Parameterize queries. Version and test migrations and recovery. Document retention.
Never silently overwrite user settings or make destructive schema changes.

## ERR-001 — Preserve failures

Handle or propagate every error. Preserve internal causes, report actionable sanitized messages and
stable machine identifiers, and log failures once. Release resources on every path. Reject invalid
input. Refuse invalid required configuration. Fail closed on security or integrity uncertainty.
Isolate optional failures where safe. Do not expose stack traces or claim false success.
Deliberate production panics, unchecked extraction and broad suppressions require owner approval.
Use assertions only for appropriate internal invariants. Test failure and recovery paths.

## ERR-002 — Budget external work

Validate external responses. Bound time, output and retries. Start with local IPC 3 s, network or
database connect 5 s, ordinary HTTP, query or subprocess 30 s, shutdown 10 s. Adapt to the operation.
Retry only transient, repeat-safe operations, normally three total attempts at most. Apply exponential
backoff with jitter, respect server instructions within the overall deadline and support cancellation.

## LOG-001 — Keep diagnostics safe

Use structured fields, UTC RFC 3339 timestamps and request correlation where useful. Reserve stdout
for intended output and protocols. Send diagnostics to stderr or the designated service logging sink.
Prefer human-readable terminals and JSON services. No ANSI codes in machine output. Support ERROR,
WARN, INFO, DEBUG and TRACE. Default to INFO for services, DEBUG in development and WARN for tests,
CLIs and MCP. Remove debug artifacts. Prefer journald for system services. Use private XDG state
files only when necessary. Rotate application diagnostics at 14 days or 100 MiB, whichever comes
first. Define audit retention separately. Test redaction at maximum verbosity.

## LOG-002 — Observe meaningful failures

Where justified, measure requests, error rates, latency, resources, queue depth, dependency health,
timeouts and retries. Prefer OpenTelemetry, Prometheus and Grafana when appropriate. External
transmission remains subject to PRIV-001.
