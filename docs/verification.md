# Merge and supply chain verification

## Adopting the checks

The Rust pilot requires Bash, Git, dpkg, dpkg-dev, Python 3.10 or newer and the tools in bootstrap.sh.
Copy the reviewed scripts under scripts/, the corresponding verification fixtures under tests/,
the PR template and workflow changes in the same change as the updated Justfile and hooks.
Use full Git history. Include opened, synchronize, reopened, edited and ready_for_review events
so that title edits trigger verification. Review and pin the reusable workflow and CLI together.

Run bootstrap.sh and put target/tools on PATH. Run just setup to fetch the lockfile graph and
install hooks. For a new graph, run just review-snapshot and review docs/dependency-inventory.txt
before committing it. Verify with just check. Run just gate-fixtures for offline negative cases.

## Python automation

The scripts under scripts/ run on Python 3.10 or newer. This repository uses the
system interpreter at /usr/bin/python3 to run its own Python tests. These checks
are separate from generated consumer recipes. The pinned uv installs locked wheels
only, without building source packages or downloading interpreters.

After bootstrap, run `just python-setup` to sync target/python. Run `just python-check`
offline with target/tools on PATH. Ruff checks formatting, lint and import order.
Strict mypy checks scripts and tests against Python 3.10. Pytest includes the legacy
tests/dependencies.py fixture, and coverage.py instruments subprocesses. The Python
LCOV report at target/python.info uses the same Git baseline as Rust. All scripts
under scripts/ participate in release, verification or onboarding decisions and
require complete line coverage. The gate also requires 85% overall, 90% changed
lines and 80% branches. Missing scripts or branch evidence fail verification.

The default `just check` syncs the test environment before running the fixtures and
includes `just audit`. The scanner needs Python 3.11 or newer for its dependencies.
Set AUDIT_PYTHON to a trusted interpreter path if uv cannot find one. Hosted jobs
prefer the runner's installed Python 3.12 for this separate environment. The scanner
checks installed packages in target/python, target/python-audit and target/tools/yaml.
To investigate a failure privately, repeat the pip-audit command in
scripts/python-tools.sh with the same site-package paths and without redirection.
Do not post raw reports. Review advisories under SEC-005.

Review pyproject.toml and uv.lock together. Check source URLs, hashes, supported
wheels, native extensions, startup hooks and licenses for each supported interpreter.
The unmodified MPL-2.0 packages for CA certificates and path matching are development tools.
Keep the Python environments outside Rust distributions. The YAML environment
continues to use the independently hashed requirements in scripts/quality/.

## Shell and documentation checks

Copy scripts/quality/ including requirements.txt and both npm manifests, scripts/docs.py, tests/test_docs.py,
tests/formats.test.mjs and both Bats files with the managed template update. Install curl,
GNU tar, xz and coreutils before bootstrap. The Linux x86_64 bootstrap installs Node.js
and runs lockfile-based npm ci with lifecycle scripts disabled and a three-minute deadline.
The KaTeX override keeps the Markdown math parser on a patched release. Review npm audit,
licenses and integrity hashes whenever the lock changes. Rerun bootstrap after updates.

Bootstrap uses the existing /usr/bin/python3 and a project-local uv environment. It forbids
interpreter downloads and requires hashed wheels. The owner approved ShellCheck and yamllint
under DEP-002 for standalone development checks. Keep these GPL tools out of application
artifacts. The unchanged pathspec dependency (MPL-2.0) stays in the same isolated environment.
Review upstream notices, versions and wheel hashes before updating requirements.txt.

Run `just shell-check` to run ShellCheck and shfmt on tracked Bash and Bats files
including templates. Use
`just docs-check` for Markdown style, spelling, relative links and anchors, workflow lint,
strict yamllint, JSON, TOML, Mermaid and warning-free rustdoc. Use the installed Prettier binary under
target/tools/docs/node_modules/.bin with `--no-config --no-editorconfig --single-quote
--print-width 100`. Keep the generated npm lock in npm format. Use .schema.json for schemas
and a relative path to a tracked JSON schema in `$schema` for instances. Validation supports
draft 7, 2019-09 and 2020-12 without fetching references. The separate Wednesday workflow
checks public HTTP and HTTPS links on the default branch. Review destinations before adoption.

The pilot checks nonempty profile files, shell example syntax and issue references in code
annotations. The source README exercises fixed commands in a temporary project. Consumer
READMEs may include `standards doctor` for read-only inspection. Other application examples
need project tests. Private repositories identify themselves with “repository is private”
and document licensing in the README. Review API semantics, deferral approvals, issue status,
visibility and threat model scope manually. For Rust changes under src/, add an Unreleased
bullet or give the reason for internal work in a `Changelog-Not-Needed: reason` commit trailer.
Preserve the trailer in the squash commit. Run `just gate-fixtures` for isolated failure cases.

## Compiler compatibility

Use rustup from the repository root. A clean setup needs network access for toolchains, the
checksum-pinned tools, the dependency graph and the advisory database. Use a dedicated
`RUSTUP_HOME` to isolate toolchain downloads. After setup, verify the selected compiler and
matching LLVM tools, then run the locked tests with the minimum and stable compilers.

```bash
cargo run --locked -- doctor --trusted
rustup toolchain install 1.85.0 stable --profile minimal --no-self-update
cargo +1.85.0 test --locked
cargo +stable test --locked
```

The reusable workflow runs the pinned checks on Ubuntu 26.04, 24.04 and 22.04. The 24.04 job
also tests the project's minimum on every run and current stable on the Monday UTC scheduled run.
Keep the daily trigger. Each new PR run supersedes earlier runs for that PR in the same workflow.
Pushes and schedules use distinct run IDs. All three jobs must pass the final gate.

Before adopting this revision, set `package.rust-version` in the root Cargo package to the
minimum verified for that project. The Ubuntu 24.04 job uses jq to read the resolved value from
Cargo metadata. A missing minimum or a virtual workspace without a root package fails the check.
The CLI's minimum does not set a consumer's minimum. Review the project-owned development pin
and the shared workflow revision together.

Aim for lightweight checks within one minute, static analysis within three, PR verification
within ten and compatibility within twenty. Each matrix job times out after twenty minutes.
Review the [CI-002 retention requirements](../standards/core/delivery.md) separately. This
workflow uploads no artifacts. The standards repository uses a 14-day Actions retention
default. Set PR builds to seven days if introduced. Plan separate storage for 90-day
benchmarks. Follow the [lifetime release evidence procedure](release-review/retention.md)
before activating publication.

## Git and review

Use the PR title verbatim as the squash subject, including any suffix, at most 72 characters.
Use a Conventional Commit prefix and a work-type branch such as feat/7-review-gate.
Dependabot-authored PRs may use dependabot/ branches. Their titles and files still require review.
Never put issue text or branch names directly into executable shell fragments. CI passes PR metadata
through quoted environment variables. Recheck the verified title and exact SHA before merging.

CI and hooks check whitespace, conflict markers and prohibited files, including private environment
files, local credentials, raw keys, generated targets and dependency trees. Synthetic .env.example,
.env.template and .env.sample files are allowed and remain subject to the secret scan.
The main workflow rechecks the merged subject and files. The always-running quality gate accepts
only a successful matrix. Missing, skipped, cancelled or failed verification cannot satisfy it.

For solo work, record self-review, AI review and the successful quality gate. On adding a maintainer,
obtain owner approval to require independent human review, dismissal of stale approvals and resolved
conversations in the branch rules. Until available, verify reviews manually on each head SHA.

## Dependency review

The Linux inventory records package and version, license expression, SHA-256 of upstream notice texts,
features, build scripts and procedural macros, then dependency edges with their kinds. Include
transitive, build and test dependencies conservatively. Compare the snapshot diff with Cargo.lock
and review new hooks, source changes, transitive packages and license obligations before merging.
Do not accept a regenerated snapshot as approval. Run just licenses after fetching the locked graph.
This checks Cargo Deny sources and licenses, compares the snapshot and generates
target/THIRD_PARTY_NOTICES from the resolved crate files. Unknown notice layouts require review.
Review the actual distribution graph, target, enabled features and external components separately
before packaging. No publication is authorized by this check.

## Private vulnerability handling

Run just audit with current advisory data. Cargo Audit and Cargo Deny block on detected vulnerabilities
or scanner failures. This conservative check includes high and critical findings and protects
release preparation. The offline fixture tests synthetic high and critical findings and a patched
version. Do not publish diagnostic payloads. Inspect cargo audit and cargo deny check advisories
privately if verification fails.

Create a restricted record with the detection time, affected revisions and versions, dependency path,
reachable code, build and runtime exposure, severity, evidence, mitigation, owner and deadline.
Escalate active exploitation immediately. Notify the maintainer privately on detection of high or
critical issues, uncertain impact, missed deadlines or blocked remediation. Target critical fixes
within 24 hours, high within 7 days, medium within 30 days and low within 90 days of detection.
Keep affected high and critical releases blocked. Document false positives privately. Any acceptance
requires explicit owner approval under CORE-004. Verify the fix, record successful scans and agree
on disclosure timing before sharing details.
