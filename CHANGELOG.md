# Changelog

## [Unreleased]

- Bind release verification to the owner inputs, exact run and asset IDs. Add private
  evidence collection, integrity checks and restore tests. Require independent backup
  verification before activation.
- Propose an inactive release pipeline and use a neutral Debian package description.
  Local candidates remain unsigned and must stay private.

## [0.1.1] - 2026-12-28

This tooling patch keeps policy 0.1.0 and its reviewed revision. CLI flags, exit codes
and JSON fields are unchanged. The version command reports 0.1.1. Publication remains
disabled pending signed release verification and authenticated build provenance.

Pilot users can keep their manifests. [Preview the update](docs/profiles.md), preserve
local Just recipes and review any workflow changes. Pin both workflow references to
the same reviewed tooling commit. For source verification, install dpkg-dev and provide
a Python 3.11+ interpreter for the audit tool. The scripts still support Python 3.10.

### Fixed

- Derive Debian runtime requirements from the staged executable and verify the package
  maintainer and dependency fields on the oldest supported Ubuntu runner.
- Preserve third-party notices in the Debian copyright file on minimal Ubuntu images.
- Build weekly rehearsal packages on Ubuntu 22.04 for compatibility with older glibc.

### Changed

- Allow read-only manual maintenance and external link checks on main.
- Verify Python automation with locked wheels, Ruff, strict mypy, pytest, coverage.py and
  pip-audit. The audit tool needs a separate Python 3.11 or newer interpreter.
- Update the TOML parser to 1.2.3 and remove the older duplicate Winnow dependency.

## [0.1.0] - 2026-12-25

Initial Linux x86_64 pilot. This is the first version, with no earlier published release
to upgrade from. Until publication, use a reviewed commit for source builds.

Existing pilot users should [preview the migration](docs/profiles.md), preserve custom
Just recipes and update both workflow references to the same reviewed tooling commit.
Run the [verification steps](docs/verification.md) before merging. The generator checks
layout and drift. Each project must still verify its own native tools and workload tests.

### Added

- Verify owner-signed SSH release tags against an external public key and current remote refs.
  Artifact checks now require RELEASE_SSH_PUBLIC_KEY. Publication remains disabled.
- Generate and check supplemental language and workload recipes without replacing project files.
- Screen Cargo patch evidence and schedule maintenance reviews and optimized tests.
- Build unsigned Linux rehearsal packages with checksums, dependency metadata and payload tests.
- Check Bash, documentation examples, internal links and configuration in the Rust pilot.
  Copy the updated scripts and test fixtures before rerunning bootstrap.
- Declare Rust 1.85.0 for the CLI and pin development to 1.99.0 with matching LLVM tools.
- Verify Ubuntu 26.04 alongside 24.04 and 22.04, test the project minimum and check stable weekly.
  Consumers must declare a root package Rust minimum before adopting this workflow.
- Cancel superseded PR verification while keeping main and scheduled runs independent.
- Verify pinned tool versions on request and bound child verification and downloads.
- Verify PR metadata, prohibited files, dependency graphs and attribution alongside both advisory checks.
- Add offline release planning and candidate checks without publication authority.
- Validate Rust components, reviewed template upgrades and independent exception evidence.
- Check aggregate, changed, critical and instrumented branch coverage separately.
- Baseline production standards, language and workload profiles, and adoption procedure.
- Rust pilot CLI, verification workflow, project-local tool bootstrap and templates.

[0.1.0]: https://github.com/KyleTheAutomator/engineering-standards/tree/v0.1.0
