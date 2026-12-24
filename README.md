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

The first policy revision targets 0.1.0. Until a signed release exists, use the exact reviewed Git
commit for pilot adoption. Never claim conformance on the basis of a manifest alone. The
[implementation plan](docs/adoption.md) identifies which checks still require review.

The [MIT license](LICENSE) covers this repository. Consuming projects choose their own license.

## Rust pilot

On Linux x86_64 use Rust 1.99.0 with Clippy, rustfmt and llvm-tools-preview. Review bootstrap.sh
before running it. It downloads pinned, checksum-verified development tools into target/tools.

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

The pilot does not publish releases. Signed tags and release verification remain prerequisites.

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
