# Verify an exception

CORE-004 requires explicit owner approval. The validator compares each proposal with a separately
provisioned, current owner receipt. It never creates approvals, grants itself permissions or skips
an existing check. Recording a valid exception does not automatically relax any gate.

## Request

Keep sensitive details in the private review channel. After owner review, put one
`[[exception]]` table per exact existing file in `.standards/exceptions.toml`. For example,
these synthetic values document the format and do not grant approval.

```toml
[[exception]]
id = "EXC-001"
issue = 42
rule = "TEST-002"
scope = "src/storage.rs"
rationale = "Porting the storage adapter"
risk = "Incomplete legacy coverage"
mitigation = "Read-only operation"
remediation = "Add adapter regression tests before enabling writes"
reviewer = "example-owner"
approval_ref = "a123456789012345678901234567890123456789"
approved_at = "2026-01-01T00:00:00Z"
reviewed_at = "2026-01-01T00:00:00Z"
expires_at = "2026-03-01T00:00:00Z"
category = "coverage"
```

Use RFC 3339 timestamps. Approval is effective at the specified instant. Expiry is exclusive.
Review is due three calendar months after the last verified review. Updating review evidence must
preserve the original approval and expiry. Expired records require a new decision.

- `tests`, `coverage`, `tooling` and `debt` allow at most 90 days.
- `architecture` allows 180 days and `permanent` requires annual reassessment.
- `security` requires a `discovered_at` timestamp and a `severity` of `critical`, `high`, `medium` or
  `low`. The pilot caps security records from discovery at 24 hours, 7 days, 30 days and 30 days
  respectively. Security and privacy rules require this category. Active exploitation still needs
  immediate assessment.

## Independent approval lookup

The trusted operator verifies the owner's identity, issue, classification, scope and explicit
decision against the immutable review commit referenced by the full 40-digit hexadecimal
`approval_ref`. Never generate receipts from a proposed checkout. An owner-controlled Linux
environment may provide a registry at `/etc/engineering-standards/approvals.toml`. Provisioning
requires separate authorization. The CLI only reads it. The directory and file must be root-owned
and cannot be group- or world-writable. The file must be regular with one link.

```toml
owner = "example-owner"
[[project]]
checkout = "/absolute/path/to/verified/checkout"
[[project.approval]]
# Include every field from the independently verified approval.
```

The trusted operator must bind each canonical path to the intended checkout and avoid reusing
paths for other repositories. Each proposed record must match one active receipt in full, including
its owner. Revoke by removing the active receipt from the independent registry. The next check
rejects the proposal. Do not reuse stale snapshots. The pilot does no remote identity or revocation
lookup. If current independent evidence is unavailable, leave the registry absent. Checks then reject
any proposal, including on hosted CI without trusted provisioning.

Run `standards exceptions` to inspect accepted IDs, rules and expiry. `standards check` and
`standards verify` perform the same validation. No registry is needed without exception records.
