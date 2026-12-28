# Inactive release proposal for v0.1.1

Publication is on hold. This [workflow](release.yml) lives outside the workflows
directory. Every job has a false guard. No tag, identity token, attestation or
deployment is authorized by this proposal. Do not sign the current main tip.
Activation would change the commit the owner must review and sign.

## Implementation and review plan

1. Keep the [owner verification](../release-rehearsal.md) on main. Check the
   owner's independently recorded tag object against the public signer pin,
   remote main, the dispatch SHA and the reviewed [patch plan](plan.json).
   Require successful Quality and owner runs for that commit. Review the
   owner run inputs before approving attestation and again before publication.
2. Build once on Ubuntu 22.04. Validate the local evidence then hand off only
   the five payloads and their manifest. Bind the exact set to its manifest
   digest. Rebuild the signed pilot commit separately as a recovery fixture.
   No previous package was published.
3. Test the same bytes in three network-disabled Ubuntu containers. Allow
   only the attestation job to request an identity and write attestations.
   Check provenance against the repository, hosted builder, workflow, tag
   and source commit. Keep release writes behind the release environment.
4. Recheck identity and digests after approval. Upload to a new draft, verify
   the downloaded draft before making it public and repeat independently.
   Stop on failure. Leave partial drafts for owner inspection. Never replace
   assets, move tags or retry a partial release automatically.

## Activation blockers

**The owner must verify an independent backup and restore before activation.**
The [retention procedure](retention.md) covers custody, recovery and sign-off.
A local copy and a passing workflow do not satisfy this gate.

The [synthetic trial](https://github.com/KyleTheAutomator/standards-release-trial-20261228/actions/runs/52375973444)
covered two approvals, authenticated text and a private draft download. A
[separate cancellation](https://github.com/KyleTheAutomator/standards-release-trial-20261228/actions/runs/52375883739)
stopped before attestation. Production tag verification, public promotion and
post-publication downloads still need their own evidence.

Require separate owner review of the executable workflow, pinned actions and
images, token scopes, signer fingerprint, runtime isolation and protected tag
rules. Confirm owner review without administrator bypass. Require clean release
notes with absolute links, reviewed package metadata, upgrade evidence and
independent CycloneDX schema validation. Reject reruns. Start a fresh dispatch
only after resolving failures and inspecting any partial draft. Never promote
a retry over an existing version.

The read-only owner run title binds both dispatch inputs. Verify the signed tag
and current refs again after each protected wait. Check all six subjects against
the exact hosted run and attempt. Use the promoted release ID and numeric asset
IDs for independent download. A failed public check requires immediate owner
investigation and a new version for corrections.
