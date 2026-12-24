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
policy, reviewed deny.toml and CI integration separately. Update restores missing files and refuses
to overwrite conflicts. Status and check inspect files offline. Doctor also checks PATH. Exceptions
fails closed when approval evidence needs review. Only run verify in a trusted checkout because it
executes just check. Append --json for machine-readable output. Exit zero means the requested
operation succeeded. Review the message for its scope.

The pilot does not publish releases. Signed tags and release verification remain prerequisites.
