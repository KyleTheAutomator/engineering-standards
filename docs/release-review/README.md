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

Require separate owner review of the exact executable workflow, action and image
pins, token scopes, signer fingerprint, runtime isolation and tag rules. Confirm
the protected environment still requires owner review without admin bypass.
Review the changelog, package metadata, upgrade evidence and full CycloneDX
schema independently. Establish release-lifetime evidence storage before activation.
Temporary Actions artifacts expire. Keep approvals, run logs, source, attestations,
manifest and downloaded assets with the release record.

Exercise denied and canceled approvals, duplicate drafts, stale refs, failed
checks, tampering and actual authenticated downloads in an approved isolated
trial before enabling publication. A failed public download check needs immediate
owner investigation and a new version for corrections. Do not infer successful
service integration from local fixtures.
