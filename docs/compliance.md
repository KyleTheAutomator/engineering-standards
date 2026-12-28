# Engineering standards control review

This review covers all 53 rule IDs at `c272c9500394e48de352138a941d6f618b11aa4c`.
The policy pin is `098f4b35184d3ac8c69c826fa348efcab6e0597a`. Only table formatting
changed in the standard texts between those commits. This is a source review for
tracker #16. It does not certify a deployment, authorize a release or waive a rule.

**Check** identifies executable evidence for part of a rule. **Review** requires
human judgment or independent evidence. **Gap** identifies unfinished implementation.
**Profile** covers a downstream workload outside this CLI's runtime. Evidence in one
language or target does not establish coverage elsewhere.

## Priorities

1. **Hold publication.** The owner-signed v0.1.0 tag identifies commit 02d4c9b.
   The [owner verification](https://github.com/KyleTheAutomator/engineering-standards/actions/runs/51897662526)
   passed. Later changes on main require their own release review. See the
   [release rehearsal](release-rehearsal.md) for the remaining publication controls.
2. **Verify Python automation.** At the reviewed revision the repository lacked the
   complete PY-001 toolchain. See [Python verification](verification.md#python-automation)
   for the checks added under #28 and record the verified revision in the tracker.
3. **Record scheduled and consumer results.** Check [maintenance](maintenance.md) outcomes,
   [dependency proposals](dependency-updates.md) and [native profiles](onboarding.md).
   Review each adopter's branch rules, tool provenance, approvals and deployment risks.
4. **Preserve release evidence.** The Actions default is 14 days. Set separate retention
   for future PR builds (seven days), benchmarks (90 days) and release evidence (lifetime).

## Governance and review

| Rule     | Evidence | Scope and remaining work                                                                                          |
| -------- | -------- | ----------------------------------------------------------------------------------------------------------------- |
| CORE-001 | Review   | Explain trade-offs against the priority order in each PR.                                                         |
| CORE-002 | Check    | src/profile.rs and scripts/profiles.py check declared components and drift. Review selection for omissions.       |
| CORE-003 | Check    | Manifest pins and recognized upgrade baselines. Confirm owner consent for policy changes.                         |
| CORE-004 | Check    | src/exceptions.rs checks independent receipts and deadlines. Without trusted provisioning hosted exceptions fail. |
| CORE-005 | Check    | scripts/maintenance.py lists reviews by UTC period. Confirm actual decisions and follow-up separately.            |
| AI-001   | Review   | AGENTS.md and the agent profile define scope. Confirm behavior against the task.                                  |
| AI-002   | Review   | PR template requests evidence. Confirm exact review, checks, merge and cleanup.                                   |
| AI-003   | Review   | Verify explicit approvals independently of submitted files.                                                       |
| GIT-001  | Check    | scripts/verify-git.sh checks titles, branches and paths. Inspect remote protections separately.                   |
| GIT-002  | Review   | Confirm author and AI review, applicable human approvals and resolved discussions on the final head.              |

## Engineering and operations

| Rule     | Evidence | Scope and remaining work                                                                                             |
| -------- | -------- | -------------------------------------------------------------------------------------------------------------------- |
| ARCH-001 | Review   | CLI, profiles, approvals and tooling are separate modules. ADR 0001 records distribution choices.                    |
| ARCH-002 | Check    | tests/cli.rs covers cancellation and timeout. Review resource limits under load.                                     |
| ARCH-003 | Check    | TOML manifests, dry runs and conflict tests protect managed content. Review project settings separately.             |
| ERR-001  | Check    | CLI rejects invalid usage and tests JSON failures. Review identifiers and redaction on new paths.                    |
| ERR-002  | Check    | src/tools.rs bounds probes and verification. Bootstrap limits downloads. Inspect new subprocess budgets.             |
| LOG-001  | Review   | JSON mode isolates child output. The CLI lacks a general five-level diagnostic interface.                            |
| LOG-002  | Review   | Use existing CI logs to review timing, failures and flaky results. No production telemetry is collected.             |
| CODE-001 | Check    | rustfmt, strict Clippy and format checks. Evaluate typing, readability and supporting scripts in review.             |
| CODE-002 | Review   | Review threshold crossings and exclusions in PRs. No automated complexity measurement assumed.                       |
| CODE-003 | Check    | just docs-check validates tracked formats, selected schemas and workflow syntax. Review schema applicability.        |
| TEST-001 | Check    | CLI, migration and fixture tests exercise successful and rejected inputs. Verify regression history in PRs.          |
| TEST-002 | Check    | scripts/coverage_gate.py checks total, critical and changed Rust lines. Unavailable branch counters stay unmeasured. |
| TEST-003 | Check    | Temporary projects and offline fixtures isolate tests. Weekly maintenance adds optimized tests and packaging.        |
| DOC-001  | Check    | Formatting, links, spelling, Mermaid, fixed examples and Rustdoc run locally. External links run separately.         |
| DOC-002  | Check    | scripts/docs.py checks required files and Rust changelog decisions. Review completeness and release notes.           |
| DOC-003  | Check    | README documents CLI contracts. Issue references alone cannot prove deferral approval.                               |
| CI-001   | Check    | Main requires the GitHub Actions quality gate. Confirm local hook installation in each checkout.                     |
| CI-002   | Check    | Read-only matrix with pinned checkout and 14-day log retention. Review any new artifact storage separately.          |
| CI-003   | Check    | Local and hosted checks share Just recipes, including weekly extended and candidate runs.                            |

## Security and release

| Rule     | Evidence | Scope and remaining work                                                                                                   |
| -------- | -------- | -------------------------------------------------------------------------------------------------------------------------- |
| SEC-001  | Review   | Profile checks require an MCP threat model. Review the CLI's own installer and execution boundaries.                       |
| SEC-002  | Review   | Read-only CI and explicit trusted probes. Review permissions, destinations and new capabilities.                           |
| SEC-003  | Check    | Temporary files, path checks and per-file replacement in src/profile.rs. A multi-file update can require retry.            |
| SEC-004  | Check    | Staged and history secret scans. Verify credential scope and rotation outside Git.                                         |
| SEC-005  | Check    | Cargo Audit and Cargo Deny block findings. Review reachability and deadlines privately.                                    |
| PRIV-001 | Review   | Redacted scans and isolated diagnostics. Review sensitive output and any outbound reporting.                               |
| DEP-001  | Check    | scripts/dependencies.py checks the locked Linux graph and executable hooks. Review non-Cargo tools separately.             |
| DEP-002  | Check    | Cargo Deny and generated notices cover the reviewed graph. Check the exact distribution contents and approvals.            |
| DEP-003  | Check    | Read-only screening covers two leaf crates and rejects incomplete evidence. Review other proposals manually.               |
| REL-001  | Check    | scripts/release_check.py tests numeric increments and review references. Independently confirm compatibility and approval. |
| REL-002  | Gap      | Tag verification passed. Approved publishing, authenticated provenance, runtime recovery and download checks remain.       |
| REL-003  | Check    | Migration tests cover interruption and conflicts. Verify stable deprecation evidence, support windows and rollback.        |

## Languages and workloads

| Rule     | Evidence | Scope and remaining work                                                                                       |
| -------- | -------- | -------------------------------------------------------------------------------------------------------------- |
| RUST-001 | Check    | Locked Cargo build, Clippy, documentation, coverage, security and minimum compiler checks.                     |
| GO-001   | Profile  | Verify modules, race tests, fuzzing and vulnerability checks in a real Go project.                             |
| PY-001   | Gap      | Local scripts lack a uv project lock, Ruff, strict mypy, pytest coverage and pip-audit gates.                  |
| TS-001   | Profile  | Verify pnpm locks, strict compiler settings, browser tests and audits in the consuming project.                |
| SH-001   | Check    | ShellCheck, shfmt, Bats and tests/test_native_profile.py cover scripts, templates and Bash onboarding.         |
| SQL-001  | Profile  | Verify dialect lint, isolated migrations and recovery against the actual database engine.                      |
| CLI-001  | Check    | tests/cli.rs covers help, version, JSON, errors and cancellation. Review installation and recovery per target. |
| LIB-001  | Profile  | Require consumer API tests, examples, compatibility and minimum-version evidence.                              |
| DESK-001 | Profile  | Verify session privileges, isolation and service recovery in the adopting project.                             |
| MCP-001  | Profile  | A threat model file alone cannot prove schema checks, authorization, protocol recovery or cancellation.        |
| SVC-001  | Profile  | Verify authentication, deadlines, load, recovery and applicable API contracts in the service.                  |
| WEB-001  | Profile  | Verify browser support, server validation, session controls and end-to-end flows in the application.           |

## Evidence for tracker #16

The [Monday quality run](https://github.com/KyleTheAutomator/engineering-standards/actions/runs/52318646968)
on 02d4c9b passed the Ubuntu matrix and stable Rust. The 2026-W53 maintenance run had
no recorded result when reviewed on December 28. A manual run on that clean revision
passed optimized tests, drift checks and unsigned packaging. All five payload checksums
matched. Confirm the hosted maintenance and external link runs separately.

Mixed onboarding tests exercise the recipe generator with substitute commands and a
native Bash fixture. Check each workload guide, threat model where applicable and actual
test behavior in the adopting project. No downstream project is certified by this review.

A local amd64 package from 02d4c9b installed and ran in disposable Ubuntu 22.04,
24.04 and 26.04 containers. Removal preserved a test file. All three default images
excluded the standalone notices file. Ubuntu 22.04 also reported a weak GLIBC_2.39
version warning. Track these findings in #29. There is no prior published version
for a real upgrade and rollback test.
