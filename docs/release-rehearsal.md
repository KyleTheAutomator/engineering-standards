# Release rehearsal

Publication is disabled. This repository has no publishing job, deployment token or automated
signer. Neither a successful rehearsal nor a file in a pull request grants release approval.

## Prepare a release PR

Review the actual API, protocol, configuration, data and CLI changes against the previous release.
Update Cargo.toml and Cargo.lock together. Retain Unreleased and insert a dated changelog section,
for example `## [0.1.1] - 2026-12-24`, with meaningful changes and migration guidance. Prior dated
release sections must follow it. Run just review-snapshot and inspect dependency changes. Run
just check and verify the reviewed CI head. Do not publish or sign from a developer checkout.

Use a local JSON review plan. For a patch after a published 0.1.0 the inputs would be

```json
{
  "previous": "0.1.0",
  "class": "patch",
  "breaking": false,
  "compatibility": "The existing flags, exit codes and machine output are unchanged."
}
```

Run `python3 scripts/release_check.py /path/to/plan.json` in the trusted candidate checkout.
The current Unreleased-only changelog intentionally fails this preflight. For the first
0.1.0 release use previous 0.0.0 and class minor. Supported increments are patch, minor
and major on numeric versions. Prereleases require separate channel review.

For 1.0.0, major releases and all breaking changes, supply an approval_reference locating the
owner's review on GitHub. A reference is only a locator. Verify the owner's identity, approval,
exact reviewed revision and scope separately. A breaking change also requires migration text
and a minor increment before 1.0 or a major increment thereafter. Stable removals require
deprecated_in naming a prior dated release at least one minor behind the previous version and
at least 90 days before the candidate. Manually verify the replacement, migration, recovery
instructions, known limitations and supported-version commitments.

## Check the candidate

Only use the artifact mode in a trusted, clean checkout after an independently authorized signer
and protected tag process are available. Run just licenses to regenerate notices. The future
read-only verifier should receive the immutable tag object ID from outside the candidate directory.

```bash
python3 scripts/release_check.py /path/to/plan.json \
  --artifacts /path/to/candidate --tag-object "$REVIEWED_TAG_OBJECT"
```

The tool checks an annotated v-prefixed tag bound to HEAD and runs git verify-tag. It rejects
lightweight tags, unsigned tags, changed objects and inconsistent source references. A verifier
must separately validate signer identity against an independently managed trust list, confirm the
same remote protected tag and main revision, and reject reused versions. Never expose private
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
