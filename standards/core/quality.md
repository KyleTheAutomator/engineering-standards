# Quality and testing

## CODE-001 — Make intent visible

Use idiomatic, descriptive American English names. Prefer meaningful verbs, condition names for
booleans, standard abbreviations and named domain constants. Limit single letters to conventional
local scopes. Minimize visibility and mutability. Prefer early returns and exhaustive state handling.
Remove dead code, temporary debugging, speculative layers and unused imports. Use strict typing.
Document localized suppressions. Broad bypasses require approval. Format automatically in UTF-8
without BOM, LF, one final newline, no unintended trailing whitespace and a 100-column target.
Follow native formatter output. Fail on compiler, linter or type errors and warnings.

## CODE-002 — Review complexity

Review the following metrics in context. Justify threshold crossings without artificial splitting.
These are review triggers, not mechanical violations. Exclude generated code.

| Metric                | Preferred maximum | Review threshold |
| --------------------- | ----------------: | ---------------: |
| Function lines        |                30 |               50 |
| File lines            |               300 |              500 |
| Parameters            |                 4 |                6 |
| Nesting               |                 3 |                4 |
| Cyclomatic complexity |                10 |               15 |
| Cognitive complexity  |                10 |               15 |

## TEST-001 — Define behavior

Write and run a failing regression test first for reproducible defects. Prefer tests first for
features. Establish baselines and characterize existing behavior before refactors. Test successful,
invalid, boundary, permission, timeout, cancellation, cleanup and recovery paths where applicable.
Use descriptive behavior names, deterministic independent execution, meaningful assertions and
reproducible seeds. Never weaken tests to fit implementation. Treat flakes as defects. Require
approval and tracked remediation for quarantine. Investigate infrastructure failures before retries.

## TEST-002 — Measure coverage

| Metric                                                       | Minimum | Target |
| ------------------------------------------------------------ | ------: | -----: |
| Overall lines                                                |     85% |    95% |
| Branches where reliably measurable                           |     80% |    90% |
| New executable lines                                         |     90% |   100% |
| Security-critical, authorization and critical business logic |    100% |   100% |

Block violations unless approved. Investigate regression. Document exclusions such as third-party
or generated code. Require an approved remediation plan for existing shortfalls. Verify meaningful
assertions independently of coverage. Review reproducible performance regressions of 10% or more.

## TEST-003 — Isolate standard verification

Use unit and integration tests, public contract tests, executable smoke tests and end-to-end tests
for critical flows. Apply security tests, property testing, fuzzing high-risk parsers, benchmarks,
load, stress and mutation testing according to risk. Prefer real isolated resources over test doubles.
Do not depend on test order, arbitrary synchronization sleeps, outside networks, production data,
real credentials, elevation or the active desktop. Clean up resources even on failures.
Separate live tests, require scoped permission, explain effects, validate prerequisites and restore
state where possible. Record what ran and any unverified behavior.
