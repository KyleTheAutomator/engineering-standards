# Documentation

## DOC-001 — Write for the reader

Use professional American English, active voice, sentence case, established terms and runnable,
language-tagged examples. Keep Markdown authoritative. Prefer relative links, Mermaid sources,
native API docs and repository-first publishing. Consider GitHub Pages when justified. Verify
internal links, required files, spelling, formatting, examples, diagrams and APIs in CI. Check
external links separately on schedule.

## DOC-002 — Document behavior with changes

Maintain README, CHANGELOG, AGENTS and licensing policy. Cover purpose, limits, supported systems,
prerequisites, installation, quick start, examples, configuration, troubleshooting, security,
development and licensing. Provide CONTRIBUTING for contributions, SECURITY for public projects,
architecture for significant systems, threat models per SEC-001 and ADRs for costly, security-relevant
or architectural decisions. Include date, status, context, choice, alternatives and consequences.
Small projects may consolidate guides.

Use Keep a Changelog with Unreleased, Added, Changed, Deprecated, Removed, Fixed and Security as
applicable. Update in the same PR for user-visible changes. Include ISO dates, tag links, breaking
changes and migration steps. Preserve coordinated disclosure.

## DOC-003 — Explain contracts and constraints

Document public APIs, side effects, errors, permissions, preconditions, concurrency and cancellation.
Explain non-obvious private constraints, security decisions, workarounds and invariants. Avoid
restating code or preserving obsolete implementations. TODO, FIXME and HACK annotations require
owner-approved deferral and a tracked GitHub issue. State when workarounds can be removed.
