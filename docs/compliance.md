# Engineering standards control review

This review covers all 53 rule IDs at `252019b16ae6b17e9e8ec5fa644cdcc52063b75e`.
The policy pin is `098f4b35184d3ac8c69c826fa348efcab6e0597a`. Only table formatting
changed in the standard texts between those commits. This is a source review for
tracker #16. It does not certify a deployment, authorize a release or waive a rule.

**Check** identifies executable evidence for part of a rule. **Review** requires
human judgment or independent evidence. **Gap** identifies unfinished implementation.
**Profile** covers a downstream workload outside this CLI's runtime. Evidence in one
language or target does not establish coverage elsewhere.

## Priorities

1. **Hold publication.** The current changelog has no dated release. Establish independent
   signer authorization, protected immutable tags, restricted publishing permissions and
   approved CI before any release. Verify full payloads, authenticated provenance, the target
   dependency graph and CycloneDX schema. Exercise install, upgrade, rollback and removal on
   disposable hosts, then independently verify the published downloads. See the
   [release rehearsal](release-rehearsal.md).
2. **Resolve CI retention.** Tracker #16 records 90 days. The policy calls for 14 days for
   logs, failed diagnostics and coverage, seven days for PR builds, 90 days for benchmarks
   and lifetime release evidence. No artifacts are uploaded by the reviewed verification
   workflow. Confirm host settings with the owner before any changes.
3. **Finish maintenance and profile evidence.** See #13 and #15. Require a reviewed
   decision on each dependency change until both eligibility and authorization are proven.
   Record actual scheduled outcomes and clean consumer runs separately from fixture results.
4. **Review each adopted repository.** Check branch rules, trusted tool provenance, approval
   records, deployment risks and behavior that a template or a passing build cannot attest.

## Governance and review

| Rule     | Evidence | Scope and remaining work                                                                                          |
| -------- | -------- | ----------------------------------------------------------------------------------------------------------------- |
| CORE-001 | Review   | Explain trade-offs against the priority order in each PR.                                                         |
| CORE-002 | Check    | Rust manifests and additive components in src/profile.rs. Broader coverage belongs to #15.                        |
| CORE-003 | Check    | Manifest pins and recognized upgrade baselines. Confirm owner consent for policy changes.                         |
| CORE-004 | Check    | src/exceptions.rs checks independent receipts and deadlines. Without trusted provisioning hosted exceptions fail. |
| CORE-005 | Gap      | Daily verification and weekly proposals exist. Complete the review calendar in #13.                               |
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
| LOG-002  | Review   | Review CI durations and failures. Document applicable measurements in #13. No external telemetry assumed.            |
| CODE-001 | Check    | rustfmt, strict Clippy and format checks. Evaluate typing, readability and supporting scripts in review.             |
| CODE-002 | Review   | Review threshold crossings and exclusions in PRs. No automated complexity measurement assumed.                       |
| CODE-003 | Check    | just docs-check validates tracked formats, selected schemas and workflow syntax. Review schema applicability.        |
| TEST-001 | Check    | CLI, migration and fixture tests exercise successful and rejected inputs. Verify regression history in PRs.          |
| TEST-002 | Check    | scripts/coverage_gate.py checks total, critical and changed Rust lines. Unavailable branch counters stay unmeasured. |
| TEST-003 | Check    | Temporary projects, shell substitutions and offline fixtures isolate tests. Assess extended tests in #13.            |
| DOC-001  | Check    | Formatting, links, spelling, Mermaid, fixed examples and Rustdoc run locally. External links run separately.         |
| DOC-002  | Check    | scripts/docs.py checks required files and Rust changelog decisions. Review completeness and release notes.           |
| DOC-003  | Check    | README documents CLI contracts. Issue references alone cannot prove deferral approval.                               |
| CI-001   | Check    | Lefthook and the reusable Ubuntu workflow run checks. Verify hook installation and required GitHub gate.             |
| CI-002   | Gap      | Read-only workflow, pinned checkout and compiler matrix. Retention remains a separate owner decision.                |
| CI-003   | Check    | Just exposes local and CI recipes. Additional scheduled testing belongs to #13.                                      |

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
| DEP-003  | Gap      | Dependabot creates proposals. Demonstrate safe patch eligibility and reject incomplete evidence in #13.                    |
| REL-001  | Check    | scripts/release_check.py tests numeric increments and review references. Independently confirm compatibility and approval. |
| REL-002  | Gap      | Rehearsal checks local tag, hashes, notices and component presence. Publication and signer authorization remain blocked.   |
| REL-003  | Check    | Migration tests cover interruption and conflicts. Verify stable deprecation evidence, support windows and rollback.        |

## Languages and workloads

| Rule     | Evidence | Scope and remaining work                                                                                       |
| -------- | -------- | -------------------------------------------------------------------------------------------------------------- |
| RUST-001 | Check    | Locked Cargo build, Clippy, documentation, coverage, security and minimum compiler checks.                     |
| GO-001   | Gap      | Require demonstrated module, sum, race, test and vulnerability checks in #15.                                  |
| PY-001   | Gap      | Tool wheels are pinned separately. Demonstrate uv project locks, lint, types, tests and audit in #15.          |
| TS-001   | Gap      | The documentation npm lock does not cover pnpm applications. Verify strict compiler and tests in #15.          |
| SH-001   | Check    | ShellCheck, shfmt and isolated Bats cover scripts and templates. Standalone onboarding belongs to #15.         |
| SQL-001  | Gap      | Demonstrate target dialect lint and isolated migration tests in #15.                                           |
| CLI-001  | Check    | tests/cli.rs covers help, version, JSON, errors and cancellation. Review installation and recovery per target. |
| LIB-001  | Profile  | Require consumer API tests, examples, compatibility and minimum-version evidence.                              |
| DESK-001 | Profile  | Verify session privileges, isolation and service recovery in the adopting project.                             |
| MCP-001  | Profile  | A threat model file alone cannot prove schema checks, authorization, protocol recovery or cancellation.        |
| SVC-001  | Profile  | Verify authentication, deadlines, load, recovery and applicable API contracts in the service.                  |
| WEB-001  | Profile  | Verify browser support, server validation, session controls and end-to-end flows in the application.           |

## Follow-up implementation for tracker #16

The matrix above records the baseline findings. Reassess the following controls at the
reviewed merge commit and record the actual runs on the tracker.

- [Maintenance](maintenance.md) adds a read-only UTC review calendar, weekly optimized tests
  and a local packaging rehearsal. [Patch screening](dependency-updates.md) requires current
  GitHub evidence. Lock-only proposals still require inventory review. There is no merge token.
- [Mixed onboarding](onboarding.md) generates separate component recipes, checks native file
  requirements and detects drift. An isolated recipe test checks orchestration. Each adopter
  still needs real native toolchain results, approved pins and workload-specific tests.
- [Packaging](release-rehearsal.md) checks local payloads and the reviewed dependency graph.
  The process does not prove signer trust, hosted provenance or publication readiness.
- Retention, repository permissions, release signers and administrative enforcement remain
  independent of these source checks. Inspect live settings before declaring compliance.
