# Git and continuous integration

## GIT-001 — Keep history reviewable

After bootstrap, use short-lived lowercase kebab-case branches from main and mandatory PRs.
Prefix branches by work type and include an issue number when available. Use Conventional Commits
with an imperative subject up to 72 characters, optional scope, rationale, references and explicit
breaking changes. Keep commits cohesive. Isolate unrelated changes. Squash merge verified commits
into linear protected history and delete merged branches. Block deletion and force pushes to main.
Preserve genuine authorship. Disclose substantial AI contributions in PRs.

## GIT-002 — Review before merging

Track significant features, reproducible defects, debt, architectural and breaking changes as issues.
Use private disclosure for vulnerabilities. Explain motivation, changes, checks, risks, migration and
related issues. Review correctness first. Consider splitting above 500 changed lines and justify over
1,000 excluding mechanical changes. Require self-review, automated verification and AI-assisted review
for solo projects. Require independent human approval with stale approvals dismissed on collaborative
projects. Require explicit security review when relevant and owner approval for reserved decisions.
Resolve conversations. Enforce rules on GitHub where supported. Never bypass checks.

## CI-001 — Verify independently

Use Just locally and in GitHub Actions. Install Lefthook through setup. Check staged secrets, whitespace,
conflicts, prohibited files and formatting before commit, Conventional Commits on commit-msg, and
lightweight lint, type, unit and standards checks before push. Target 5 s, 1 s and 60 s respectively.
Recheck in CI. Use a final quality-gate job that rejects missing or unsuccessful mandatory checks.
Require builds, formatting, lint, types, applicable tests, coverage, security, secrets, licensing,
standards and current docs for changes, main and releases. Monitor main after merge.

## CI-002 — Protect the pipeline

Use GitHub-hosted Ubuntu LTS runners by default. Verify previous supported LTS and minimum toolchains.
Check current stable compatibility weekly. Use pinned reusable workflows and read-only permissions.
Separate untrusted code from credentials and publication. Avoid interpolating untrusted inputs.
Bound runtime. Cache safely and cancel superseded verification. Review workflow edits for security.
Require approval for permission expansion, self-hosting and spending. Exclude sensitive diagnostics.
Retain PR builds 7 days, logs, failed diagnostics and coverage 14 days, benchmarks 90 days and release
assets, SBOM and verification metadata for each published release's lifetime.

## CI-003 — Keep commands consistent

Expose applicable Just recipes for setup, build, run, fmt, fmt-check, lint, typecheck, test, coverage,
security, audit, licenses, docs, docs-check, standards, check, clean and release preparation. Separate
test-live. Add targeted test, benchmark, mutation and fuzz recipes when relevant. Never install empty
success recipes. Parallelize independent jobs. Aim for lightweight checks in 1 min, static analysis
in 3, PRs in 10, compatibility in 20 and releases in 30. Schedule extended checks weekly.
