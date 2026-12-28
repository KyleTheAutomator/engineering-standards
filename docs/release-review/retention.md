# Release evidence custody

Keep one private record per release for its entire lifetime under
`~/.local/share/engineering-standards/release-evidence` on the owner’s evidence
host. The directory must belong to the owner, use mode 0700 and have no symlink
components. Never commit these records or upload private logs to a release.
The 14-day Actions window is for collection. Archive promptly after verification,
before the earliest source run expires.

## Before activation

The owner must select independent storage with restricted access, recoverable
encryption keys and protection against overwrites or deletion. Do not grant CI
access. Restore the synthetic trial archive from that independent backup on a
separate host. Compare its SHA-256 against the independently recorded digest,
verify the internal checksums, then verify the fixture against its signed bundle.
Record the storage location, access owner, date, restore result and digest outside
the archive. An untested copy, a second folder on the same disk or read-only
permissions alone cannot demonstrate independent recovery.

## Before approval

On the owner host, record the reviewed commit, signed tag object, trusted public
key fingerprint, merged PR, owner and Quality run IDs, and release run ID. Review
the exact manifest and save its SHA-256 independently before approving publication.
Keep the original candidate, approvals and partial evidence if any step fails.
Do not reuse an ID or archive path. Capture the numeric release ID after promotion.
Keep private approval details out of public issues.

## Collect a published release

Use a clean, independently reviewed v0.1.1 checkout with full tag history, Git,
Bash, GNU coreutils and tar, jq, unzip, Python and an authenticated GitHub CLI
with read access. Review and redact the relevant run logs before assembling
the nonempty ZIP. Include the reviewed PR and release decisions there. Exclude
secrets, unredacted diagnostics and signing material. Obtain the public key from
an independent trusted source. Use the release workflow’s initial attempt only.

```bash
export RELEASE_SSH_PUBLIC_KEY OBJECT MANIFEST
bash docs/release-review/retain.sh "$RELEASE_RUN" "$RELEASE_ID" "$OWNER_RUN" \
  "$QUALITY_RUN" "$MERGED_PR" "$REVIEWED_LOGS_ZIP"
```

Here OBJECT is the independently recorded annotated tag ID and MANIFEST is the
SHA-256 of SHA256SUMS. The collector verifies the signature, downloads exact
assets by ID and authenticates their hosted provenance. It preserves the source
bundle, assets including notices and SBOM, signed bundles, release metadata,
run and job records, approvals, reviews and reviewed logs. It refuses to replace
an existing record. Record the printed archive digest separately under owner
control. Copy the sealed archive to the approved independent backup and verify
a restore before closing the release review.

## Restore and review quarterly

Use trusted tools outside the recovered record. Read the expected archive digest
from the independent register. Restore to a new private directory. Never execute
a recovered package or script.

```bash
bash docs/release-review/evidence.sh verify "$RESTORED_TAR" "$EXPECTED_SHA256"
```

This offline check validates archive integrity, inventory and cross-record
consistency. For authenticated recovery, extract only the verified copy into an
empty private directory, verify the annotated tag in an isolated clone of
source.bundle against the independently pinned owner key and compare the commit
and tag object with the register. From the trusted checkout replay the bundles
using the independently recorded release run ID, source SHA and manifest digest.

```bash
export GITHUB_REPOSITORY=KyleTheAutomator/engineering-standards
export GITHUB_REF=refs/tags/v0.1.1 GITHUB_RUN_ATTEMPT=1
export GITHUB_RUN_ID="$RELEASE_RUN" GITHUB_SHA="$SOURCE_SHA" MANIFEST
bash docs/release-review/provenance.sh "$RESTORED/assets" "$RESTORED/bundles" replay
```

During [quarterly review](../maintenance.md), check access, backup health,
digest integrity and restoration. Retain the last good copy and investigate
missing records, failed authentication or corruption before any further release.
