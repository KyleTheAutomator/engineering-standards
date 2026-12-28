#!/usr/bin/env bash
# Optional second directory stores or replays signed bundles on the evidence host.
set -euo pipefail
[[ $GITHUB_RUN_ID =~ ^[1-9][0-9]*$ && $GITHUB_RUN_ATTEMPT == 1 ]]
bash docs/release-review/assets.sh "$1" "$MANIFEST"
invocation="https://github.com/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID/attempts/1"
mode=${3:-online}
case "$mode" in
    online) [[ $# == 1 ]] ;;
    save) mkdir -- "$2" ;;
    replay) [[ -d $2 ]] ;;
    *) exit 1 ;;
esac
for file in "$1"/*; do
    name=${file##*/}
    digest=$(sha256sum "$file" | cut -d' ' -f1)
    args=()
    if [[ $mode == replay ]]; then args=(--bundle "$2/$name.jsonl"); fi
    bundle=$(gh attestation verify "$file" "${args[@]}" --repo "$GITHUB_REPOSITORY" \
        --signer-workflow "$GITHUB_REPOSITORY/.github/workflows/release.yml" \
        --source-ref "$GITHUB_REF" --source-digest "$GITHUB_SHA" \
        --signer-digest "$GITHUB_SHA" --deny-self-hosted-runners --format json |
        jq -ce --arg inv "$invocation" --arg hash "$digest" --arg name "$name" '
          first(.[] | .verificationResult.statement as $s |
            select($s.predicate.runDetails.metadata.invocationId == $inv and
              any($s.subject[]; .name == $name and .digest.sha256 == $hash)) |
            .attestation.bundle | select(.dsseEnvelope != null))')
    if [[ $mode == save ]]; then printf '%s\n' "$bundle" > "$2/$name.jsonl"; fi
done
