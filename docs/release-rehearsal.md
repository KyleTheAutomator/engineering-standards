# Release rehearsal

Publication is disabled. This repository has no publishing job, deployment token or automated
signer. Neither a successful rehearsal nor a file in a pull request grants release approval.
See the [inactive v0.1.1 pipeline proposal](release-review/README.md) for review gates.

The [owner workflow](https://github.com/KyleTheAutomator/engineering-standards/actions/runs/51897662526)
verified v0.1.0 at 02d4c9b. The tag stays bound to that commit. Do not attach a later
build from main to this tag. The current verifier requires the tag target
to equal main. It will now reject v0.1.0 because main has advanced. Preserve the original
verification and review a new version for subsequent changes.

## Owner controls

The repository reserves creation of `v*` tags for the owner. A separate ruleset blocks
updates and deletion without bypass actors. GitHub tag rules do not prove signer identity.
The `release` environment permits only matching tags and requires owner review, including
when the owner started the run. Administrator bypass is disabled. No publishing job exists.

Before tagging, the owner must register a dedicated Ed25519 SSH signing key and verify its
fingerprint independently. Keep the private key outside CI and agent access. Set the repository
Actions variable `RELEASE_SSH_PUBLIC_KEY` to the public key type and base64 data only, on one
line without a comment. Record the verified fingerprint separately. For local artifact checks
export the same public value from an independent trusted source. Do not read it from a candidate.
Missing keys, multiple keys and non-SSH signatures fail closed.

After release review and explicit authorization, the owner signs an annotated tag on the exact
verified main commit using a separate trusted signing workstation. Record the tag object SHA
independently before pushing. Confirm the version and signature locally first because the
remote tag cannot be moved. Run **Verify release owner** on main with the tag name and tag
object SHA while main is still at that commit. The read-only job checks the signature, version
and remote refs. It has no deployment privileges. Require a fresh check inside any future
approved publication workflow before requesting environment approval.

## Prepare a release PR

Review the actual API, protocol, configuration, data and CLI changes against the previous release.
Update Cargo.toml and Cargo.lock together. Retain Unreleased and insert a dated changelog section,
for example `## [0.1.1] - 2026-12-28`, with meaningful changes and migration guidance. Prior dated
release sections must follow it. Run just review-snapshot and inspect dependency changes. Run
just check and verify the reviewed CI head. Do not publish or sign from a developer checkout.

Use a local JSON review plan. For 0.1.1, use the previous signed pilot tag as the
comparison point. No 0.1.0 packages were published. The CLI version is independent
of the unchanged policy version in standards.toml.

```json
{
  "previous": "0.1.0",
  "class": "patch",
  "breaking": false,
  "compatibility": "The flags, exit codes, JSON fields and policy pin are unchanged. The CLI reports 0.1.1."
}
```

Run `python3 scripts/release_check.py /path/to/plan.json` in the trusted candidate checkout.
A changelog with only Unreleased entries fails this preflight. For the first
0.1.0 release use previous 0.0.0 and class minor. Supported increments are patch, minor
and major on numeric versions. Prereleases require separate channel review.

For 1.0.0, major releases and all breaking changes, supply an approval_reference locating the
owner's review on GitHub. A reference is only a locator. Verify the owner's identity, approval,
exact reviewed revision and scope separately. A breaking change also requires migration text
and a minor increment before 1.0 or a major increment thereafter. Stable removals require
deprecated_in naming a prior dated release at least one minor behind the previous version and
at least 90 days before the candidate. Manually verify the replacement, migration, recovery
instructions, known limitations and supported-version commitments.

## Build a local rehearsal

On a trusted, clean Linux x86_64 checkout, install the normal verification tools and
`dpkg-deb` and `dpkg-shlibdeps` from the Ubuntu dpkg and dpkg-dev packages. Run `just check` and then `just candidate`.
The recipe runs the security checks and locked release build. It creates a new directory
under target for each rehearsal. A rehearsal does not require a changelog edit.
This rehearsal is intentionally separate from the release plan and signed tag checks.

Inspect the tar archive and the script-free amd64 Debian package. The packaging test compares
their contents to the built binary, license and notices without installing software on the host.
The CycloneDX 1.6 document includes direct, transitive and build dependencies for the reviewed
Linux inventory. A disposable copy test restores a synthetic prior file and checks that adjacent data survives
removal. This does not demonstrate a real package upgrade or downgrade.
The local provenance record is unsigned. Do not distribute these outputs.

The repository's Ubuntu 22.04 Quality job also builds a candidate without publishing.
Packaging runs dpkg-shlibdeps against the staged executable and checks the final
Debian Depends and Maintainer fields. The supported runtime libraries are libc6 and
libgcc-s1. Review any new dependency, scanner warning or loader diagnostic before
distribution. Building on a newer system may raise the required glibc version.
Check /usr/bin/timeout on each Ubuntu image for the trusted verification commands.
The full development toolchain remains a separate prerequisite for project verification.

## Check the candidate

Only use the artifact mode in a trusted, clean checkout after an independently authorized signer
and protected tag process are available. Run just licenses to regenerate notices. The future
read-only verifier should receive the immutable tag object ID from outside the candidate directory.

```bash
python3 scripts/release_check.py /path/to/plan.json \
  --artifacts /path/to/candidate --tag-object "$REVIEWED_TAG_OBJECT"
```

The tool checks an annotated v-prefixed tag bound to HEAD and runs git verify-tag. It rejects
lightweight tags, unsigned tags, changed objects and inconsistent source references. It requires
the externally pinned SSH key. Independently verify the pin, remote protection, current
main revision and absence of a prior release for this version. Never expose private
keys to the build, agent or PR workflow.

The flat candidate directory contains a compressed binary archive, applicable .deb packages,
license material, THIRD_PARTY_NOTICES, sbom.cdx.json, SHA256SUMS and provenance.json.
Use lowercase SHA-256, two spaces and a simple basename per line. Cover every payload, including
the SBOM and notices, except the manifest and local provenance record. The latter is a JSON
object with commit set to the source SHA and sha256 mapping each payload name to its digest.
This local binding does not authenticate the builder. Verify independent build attestations,
the exact target graph and full CycloneDX schema separately. The pilot checks licensed component
coverage against the reviewed inventory and compares the generated notices byte for byte.

Require clean disposable Ubuntu installations per supported runtime architecture. Verify archive
paths, installed files, permissions, CLI smoke tests, previous-version upgrade, rollback, removal
and data preservation. Never execute candidate artifacts on the developer's live desktop.
Before enabling publication obtain owner approval for every new permission, distribution channel
and signing arrangement. Require successful quality, dependency, security and release checks.
After publication, independently download and verify all artifacts. Retain the original immutable
tag, approvals, manifests, attestations, evidence, SBOM and assets for the release lifetime.
Use a new version for corrections.
