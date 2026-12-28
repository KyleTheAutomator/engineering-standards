#!/usr/bin/env bash
set -euo pipefail
bash docs/release-review/assets.sh "$1" "$MANIFEST"
for file in "$1"/*; do
    gh attestation verify "$file" --repo "$GITHUB_REPOSITORY" \
        --signer-workflow "$GITHUB_REPOSITORY/.github/workflows/release.yml" \
        --source-ref "$GITHUB_REF" --source-digest "$GITHUB_SHA" \
        --signer-digest "$GITHUB_SHA" --deny-self-hosted-runners
done
