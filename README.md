# Engineering standards

Use these standards for production projects. They apply to maintainers, contributors and coding
agents. Experiments and contributions governed by another project's policy are outside this scope.

## Start here

1. Read [principles and governance](standards/core/governance.md) and identify applicable profiles.
2. Choose a [language](standards/languages/README.md) and [project profile](standards/projects/README.md).
3. Design boundaries with [architecture](standards/core/architecture.md) and
   [security](standards/core/security.md) in mind.
4. Use [quality and testing](standards/core/quality.md) and [documentation](standards/core/docs.md)
   to define acceptance criteria.
5. Follow the [delivery process](standards/core/delivery.md) and
   [release policy](standards/core/releases.md). Agents also follow the
   [working agreement](standards/agents/README.md).

## Adoption

The signed v0.1.0 tag identifies the first reviewed pilot release candidate.
[Tooling 0.1.1](CHANGELOG.md) continues to use policy 0.1.0. Existing pilot manifests
need no version change. See the [upgrade guide](docs/profiles.md) for workflow pins.
Publication remains disabled. Pin the exact reviewed commit for pilot adoption and
keep the policy revision separate from the tooling revision. Never claim conformance
on the basis of a manifest alone. The
[implementation plan](docs/adoption.md) identifies which checks still require review.

The [MIT license](LICENSE) covers this repository. Consuming projects choose their own license.

## Additional profiles and maintenance

- [Onboard Go, Python, TypeScript, Bash, SQL or mixed projects](docs/onboarding.md)
  using separate recipes alongside existing project files.
- [Review maintenance tasks](docs/maintenance.md) and [screen a dependency patch](docs/dependency-updates.md).
- [Review all 53 controls](docs/compliance.md) and the remaining evidence for each.

## Rust pilot

The CLI requires Rust 1.85.0 or newer. On Linux x86_64, rustup reads rust-toolchain.toml and
selects Rust 1.99.0 with Clippy, rustfmt and llvm-tools-preview for development. Review bootstrap.sh
and scripts/quality/package-lock.json before running it. It installs pinned development tools
under target/tools after verifying archive checksums and package integrity.
For the repository checks, provide Python 3.10+ and a Python 3.11+ interpreter for
[the isolated audit tool](docs/verification.md#python-automation).
See the [verification guide](docs/verification.md) for minimum and current stable checks.

```bash
bash bootstrap.sh
export PATH="$PWD/target/tools:$PATH"
just setup
just check
cargo run --locked -- explain TEST-002
```

For an existing Rust project, run the built executable from its root. Preview changes first.

```bash
standards migrate --language rust --project cli --dry-run
standards migrate --language rust --project cli
standards diff
standards check --json
```

Use init with the same arguments for new Cargo projects. The pilot installs the policy pin,
EditorConfig, Lefthook, bootstrap script and Justfile. Supply project documentation, license
policy, reviewed deny.toml and CI integration separately. Update migrates recognized baselines and refuses
to overwrite conflicts. Status and check inspect files offline. Doctor also checks PATH. Exceptions
fails closed when approval evidence needs review. Only run verify in a trusted checkout because it
executes just check. Append --json for machine-readable output. Exit zero means the requested
operation succeeded. Review the message for its scope.

The pilot verifies owner signatures. The [release rehearsal](docs/release-rehearsal.md)
explains the remaining checks before publication.

### Coverage evidence

Run `just coverage` with Python 3.10+ and Git history available. Local checks compare the working
tree to the merge base with origin/main. Set COVERAGE_BASE to a complete commit SHA for another
base. CI supplies the pull request base, previous push commit or current scheduled revision.
Missing history fails the check.

TEST-002 uses LLVM LF/LH totals for the 85% overall minimum. Each distinct executable source line
in the diff counts once toward 90%. The CLI checks project files and directs writes, so its entire
source tree is critical. List one repository-relative Rust file per line in critical-lines.txt.
Every executable DA line in each listed file must run. Review inventory changes as policy-sensitive.
These counters measure lines, not every expression or branch sharing a line. No manual exclusions
are configured. LLVM's production report excludes test harnesses and dependencies by default.
The gate requires 80% when branch counters exist and prints unsupported when no branches are
instrumented. Never infer a branch result from line coverage.

When adopting the Rust template, include scripts/coverage_gate.py and tests/test_coverage.py,
inventory critical files and use the corresponding reusable workflow. A missing inventory or an
unmeasured critical file blocks verification.

### Review and migration

Follow [profile adoption](docs/profiles.md) for legacy manifests, managed and shared files, workflow
pins and recovery. Review [exception verification](docs/exceptions.md) before submitting a scoped
request. Hosted checks require independent approval evidence and fail closed when it is absent.

See the [release rehearsal](docs/release-rehearsal.md) for offline checks and remaining trust decisions.

### Diagnostics and cancellation

`standards doctor` inspects PATH metadata and the project baseline without invoking tools.
Only after reviewing the checkout, PATH and LLVM overrides, run `standards doctor --trusted`.
It runs five-second, output-limited version probes against the pinned Rust compiler, Cargo, Just,
Lefthook, Gitleaks, Cargo Audit, Cargo Deny, cargo-llvm-cov, Bats, shfmt, ShellCheck,
yamllint, uv, typos, Lychee, actionlint and Node.js. It verifies llvm-cov and
llvm-profdata from LLVM_COV and LLVM_PROFDATA or the compiler's llvm-tools-preview location.

Run `standards verify` only for trusted code. It starts Just under the Linux timeout supervisor.
Use Ctrl+C to cancel the process group. The default 900-second deadline may be shortened with
STANDARDS_VERIFY_SECONDS. After a five-second termination grace period the supervisor can force
termination. Each curl download has a five-second connect timeout, 60-second attempt limit
and a 120-second retry window.

| Result        | Meaning                                                |
| ------------- | ------------------------------------------------------ |
| 0             | Requested operation passed within its documented scope |
| 1             | Usage, configuration or check failure                  |
| 124           | Verification deadline reached                          |
| 125–127       | Supervisor or invocation failure                       |
| 128 and above | Interrupted or forcibly terminated operation           |

TOOL-001 indicates missing, non-executable or failing tools. TOOL-002 indicates a version mismatch
and TOOL-003 indicates incompatible LLVM tools. VERIFY-001 indicates a deadline or supervisor
configuration error. VERIFY-002 means Just failed. In JSON mode, child output is suppressed.
Read the exit status first because a killed process may produce no JSON. Rerun the failing
recipe in a trusted terminal to diagnose locally without posting raw output.
