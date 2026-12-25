# Screen a Cargo patch

Use this read-only DEP-003 check after the normal [dependency review](verification.md).
Run the script from a trusted base checkout of the standards repository with full history
and both commits available locally. Never run a script supplied by a dependency PR to decide
whether that PR qualifies.

## Read-only report

From a clean trusted checkout at the current main commit, fetch the PR head into the local
Git object database without checking it out. For example, for PR 123 run the following
after authenticating Git and the GitHub CLI. Substitute the actual number in both commands.

```bash
git fetch origin refs/pull/123/head
just review-patch 123
```

The command reads GitHub API evidence and rechecks the base, PR and latest run after screening.
It stops on unavailable or changed evidence. It never checks out the proposal or merges a PR.

## Evidence

Get the current main SHA, PR head SHA and latest completed Quality run ID from GitHub.
Independently check the repository, workflow, author, signed revision and any manual review
requests. Stop if either SHA moves, another run begins, or exceptions or concerns exist.

The following Bash example uses authenticated, read-only GitHub CLI calls and jq. Set
`PR`, `RUN`, `BASE_SHA` and `HEAD_SHA` to your verified values first. Collect fresh evidence
in the trusted operator environment. Keep the API responses private.

```bash
set -euo pipefail
repo=KyleTheAutomator/engineering-standards
{
    gh api "repos/$repo/pulls/$PR"
    gh api "repos/$repo/actions/runs/$RUN"
    gh api "repos/$repo/actions/runs/$RUN/jobs?filter=latest&per_page=100"
} | jq -es 'if length == 3 then {pr: .[0], run: .[1], jobs: .[2]} else error("missing evidence") end' |
    python3 -B scripts/eligibility.py "$BASE_SHA" "$HEAD_SHA"
```

The offline checker reads one JSON object on stdin. The keys `pr`, `run` and `jobs` hold the
corresponding REST responses above. It reads committed blobs, including the reviewed inventory.
CI independently regenerates that inventory from cargo metadata and verifies the notice hashes
against the installed crates. A snapshot edit without the corresponding locked graph fails CI.

## Decision

A candidate must be an open, mergeable Dependabot Cargo PR against main on this repository.
All three Ubuntu jobs and the final gate must have passed on that head with the same base.
Only a single patch increase of the existing leaf crates `itoa` or `equivalent` qualifies.
These narrow candidates perform integer formatting or key comparison and have no build hooks
in the reviewed graph. Preserve every feature, edge, license, notice and hook. The only permitted
edits are the version and checksum in Cargo.lock and matching references in the inventory.

Route other changes to manual review. This includes missing inventory updates, direct manifest
edits, new packages, sensitive dependencies, unknown labels, exceptions, changes to executable
modes, unrelated edits, incomplete results and updates outside the Rust pilot.

Exit zero identifies a candidate only. No API response can establish its own authenticity or
freshness offline. Never use evidence supplied by the PR author. Confirm upstream provenance,
source and maintenance risk, reviews, signed commits and current GitHub checks independently
before any authorized merge. The checker grants no permissions and never merges or publishes.
Run `python3 -B tests/test_eligibility.py` for offline positive and rejection fixtures.
