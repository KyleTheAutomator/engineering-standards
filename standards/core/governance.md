# Principles and governance

Use RFC 2119 and RFC 8174 meanings for MUST, MUST NOT, SHOULD, SHOULD NOT and MAY. Each identifier
is permanent. Unless qualified, an instruction is mandatory. Review policy and design requirements
in the PR. Link machine-checkable requirements to the corresponding CI evidence. These baseline
rules start at 0.1.0.

## CORE-001 — Decide conflicts in priority order

Prioritize correctness, security, reliability, maintainability, readability, simplicity, performance,
resource efficiency, testability, portability, extensibility, developer productivity, backward
compatibility and speed of delivery, in that order. Explain consequential trade-offs in review.
Use the simplest sufficient solution (KISS), avoid speculative work (YAGNI) and maintain a single
authority for each fact (DRY). Do not unify unrelated concepts solely because they look similar.

## CORE-002 — Apply the right profiles

Apply the core, all relevant languages and project types, repository rules and component rules.
Language conventions govern idioms. Narrower scopes may strengthen requirements. Only the owner
may authorize weaker requirements. Apply personal preferences separately from shared policy.

## CORE-003 — Control policy changes

The owner alone approves changes to obligations, exceptions, priorities, thresholds, agent authority
or release policy. Changes to enforcement must preserve intent. Use patch versions for compatible
corrections, minor for optional additions and major for incompatible configuration or new obligations.
Pin exact versions. Update through reviewed PRs. Compatible patches and minors may merge automatically
after verification. Obtain approval for major migration. Prioritize urgent security fixes.

## CORE-004 — Record exceptions

Obtain explicit owner approval for every exception and every instance of technical debt. Require
an issue, immutable approval reference, rule, narrow scope, rationale, risk, mitigation, reviewer,
approval date, remediation plan and expiry. Keep sensitive details private. Verify approval separately
from the submitted record. Never self-approve or automatically renew. Fail checks on expired or
unverified exceptions. Review at least quarterly.

| Category                         | Default maximum                                   |
| -------------------------------- | ------------------------------------------------- |
| Security                         | 30 days, subject to shorter remediation deadlines |
| Tests, coverage, tooling or debt | 90 days                                           |
| Architecture                     | 180 days                                          |
| Permanent project constraint     | Reassess annually                                 |

## CORE-005 — Maintain adoption

Check compliance on changes, advisories daily, dependency updates and drift weekly, tooling monthly,
exceptions and policy effectiveness quarterly, and the full policy annually. Review major ecosystem
changes and new threats as they arise.
