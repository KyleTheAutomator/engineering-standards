#!/usr/bin/env bash
# These calls only read GitHub state. A successful check cannot authorize release.
set -euo pipefail
[[ $GITHUB_RUN_ATTEMPT == 1 ]]
[[ $GITHUB_REPOSITORY == KyleTheAutomator/engineering-standards ]]
[[ $GITHUB_REF == refs/tags/v0.1.1 && $(git rev-parse HEAD) == "$GITHUB_SHA" ]]
[[ $OWNER_RUN =~ ^[1-9][0-9]*$ ]]
python3 -B scripts/verify_owner.py --tag=v0.1.1 --object="$OBJECT"
python3 -B scripts/release_check.py docs/release-review/plan.json
api="repos/$GITHUB_REPOSITORY"
gh api "$api/actions/runs/$OWNER_RUN" |
    jq -e --arg sha "$GITHUB_SHA" --arg oid "$OBJECT" '
        .display_title == ("Verify v0.1.1 " + $oid) and
        .head_sha == $sha and .head_branch == "main" and .event == "workflow_dispatch"
        and .path == ".github/workflows/verify-owner.yml" and .conclusion == "success"' > /dev/null
gh api "$api/actions/workflows/ci.yml/runs?branch=main&event=push&head_sha=$GITHUB_SHA" |
    jq -e --arg sha "$GITHUB_SHA" '
        .workflow_runs[0] | .head_sha == $sha and .conclusion == "success"' > /dev/null
gh api --paginate --slurp "$api/releases?per_page=100" |
    jq -e 'all(.[][]; .tag_name != "v0.1.1")' > /dev/null
