# Adopting or upgrading a Rust pilot

Use a clean feature branch and a CLI built from a reviewed, immutable tooling commit.
Inspecting a manifest does not execute project code. Only run verification in a trusted checkout.
The profile check reports partial inspection because it cannot attest to external repository
settings, PR approvals, the provenance of a commit or the behavior of project code.

## Effective scope

The current pilot supports Rust on Linux x86_64. A repository declares one primary project.
Components inherit its obligations and can add workloads. For example, add this to standards.toml
when a CLI has a tool server under an existing directory named server.

```toml
[[components]]
path = "server"
project = "mcp-server"
```

Use a unique repository-relative directory for each component. Symlink parents and traversal
are rejected. An MCP workload anywhere in the effective profile requires a repository threat
model in docs/security/threat-model.md. Review every inherited requirement in the PR.

## Ownership

- The CLI manages .editorconfig, lefthook.yml and bootstrap.sh. Their names and ownership
  must agree with the embedded policy. A modified managed file blocks synchronization.
- Justfile is shared. After the complete managed template, leave a blank line and add the
  exact marker `# Project recipes` on its own line. Everything from the marker onward is
  preserved. An unmarked custom recipe or a modified managed prefix causes a conflict.
- Keep documentation, coverage inventory, verification scripts, deny.toml, and workflows under
  project control. Review and install these alongside the managed files. See the source tree
  at the chosen tooling commit for the required versions.
- The standards repository uses the source workflow. Consumers use the pinned workflow. Start
  with the reviewed .github/workflows/ci.yml and replace its local workflow reference as below.
  Substitute the **same reviewed 40-character commit SHA** in both positions. The pilot accepts
  only that caller layout, including the triggers and read-only permissions.

```yaml
jobs:
  rust:
    uses: KyleTheAutomator/engineering-standards/.github/workflows/rust-ci.yml@FULL_SHA
    with:
      tooling-revision: FULL_SHA
```

## Migration and recovery

1. Start a short-lived upgrade branch. Run `standards diff` or `standards update --dry-run`.
   Inspect the file plan and changed lines. Never commit or publish the preview blindly.
2. Run `standards update` only for a compatible, reviewed migration. This pilot recognizes the
   original four-key manifest, the same policy revision with a legacy 0.0.x version, and the
   reviewed 1d3a1ed and b54e88c templates. Source checkouts also recognize the Justfile
   baselines from 252019b and 04535ad. Unknown policy pins and unsupported version changes
   stop for review. Breaking migrations require explicit owner approval and a reviewed migration
   implementation. A local override cannot grant this approval.
3. The CLI preflights conflicts, stages replacements beside their destinations, checks for
   concurrent changes and atomically publishes each file. It writes the manifest last.
   A multi-file migration is restartable, not globally atomic. After interruption, inspect
   the working tree and run the preview again. Completed files are recognized on retry.
   Preserve local edits and manually reconcile unexpected content before proceeding.
4. Review project-owned files and update both workflow references. Run `standards check`,
   inspect the complete Git diff, then run `standards verify`. Submit the branch as a PR.
   Require review and the quality gate on its exact head before merging. The offline updater
   never pushes, changes repository permissions or grants approval.
