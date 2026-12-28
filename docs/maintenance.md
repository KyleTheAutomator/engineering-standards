# Maintenance reviews

The daily Quality workflow checks advisories, drift and compatibility on the supported Ubuntu
versions. Its Monday job also tests stable Rust. The weekly Maintenance workflow runs optimized
tests, offline rejection fixtures and a candidate packaging rehearsal on Ubuntu 22.04.
Build on the oldest supported runtime to avoid linking newer glibc symbols. Check for
loader warnings on each supported image. Minimal Ubuntu installations can filter out
standalone documentation. Verify the installed copyright file contains the full project
license and third-party notices even when the separate notices file is absent.
Use `just extended` and `just candidate` to reproduce these checks after bootstrap.

On Mondays, read the Maintenance job summary. Use the UTC period key as the review identifier.
Check existing maintenance issues for that key before recording a finding. A rerun produces the
same identifiers. The read-only workflow creates no issues, sends no messages and cannot grant
approval. If a schedule is missed, review the missed period manually.

| When                      | Review                                                                       | Evidence to record                                                         |
| ------------------------- | ---------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| Weekly                    | Drift, dependency proposals and extended tests                               | Signed revision, CI runs, failures, remediation owner                      |
| First Monday each month   | Compiler support and bootstrap pins, including Node, Bats, uv and Rust tools | Supported versions, upstream checksums, licenses and compatibility results |
| First Monday each quarter | Exceptions, mitigations, CI retention and policy effectiveness               | Expiries, decisions, gaps and owners                                       |
| First Monday in January   | Full policy, workload profiles and release readiness                         | Per-rule review and migration decisions                                    |

For a tool update, verify the vendor release and checksum independently. Update both bootstraps
and the CLI version checks together. Preserve a reviewed migration baseline. Test clean installs
and upgrades on the supported Ubuntu matrix. Review each dependency graph, license and install
hook before merging. Keep monthly maintenance separate from emergency vulnerability triage.

## Risk and measurement

The CLI handles local files and subprocesses. Exercise malformed input, interrupted updates,
symlinks, timeouts, cancellation, permission failures and recovery in isolated directories.
Review coverage, elapsed CI time, flaky failures and dependency age from existing logs.
Investigate reproducible slowdowns of 10% or more. No production telemetry is collected.
Reassess fuzzing when adding a custom parser and load tests when adding a long-running service.
Review mutation testing for changes to exception, release or dependency authorization logic.
A scheduled checklist is a reminder. It does not establish that the human review happened.
