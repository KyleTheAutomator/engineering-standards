#!/usr/bin/env bash
# Protected job only. Bind all writes to the newly created draft's numeric ID.
set -euo pipefail
[[ $GITHUB_ACTIONS == true && $GITHUB_WORKFLOW_REF == KyleTheAutomator/engineering-standards/.github/workflows/release.yml@refs/tags/v0.1.1 ]]
bash docs/release-review/provenance.sh assets
bash docs/release-review/source.sh
api="repos/$GITHUB_REPOSITORY/releases"
id=$(gh api "$api" -f tag_name=v0.1.1 -f name=v0.1.1 -f target_commitish="$GITHUB_SHA" \
    -F draft=true -F "body=@$RUNNER_TEMP/notes" | jq -er 'select(.draft == true) | .id')
[[ $id =~ ^[1-9][0-9]*$ ]]
mkdir staged
for file in assets/*; do
    name=${file##*/}
    asset=$(gh api "https://uploads.github.com/$api/$id/assets?name=$name" \
        -H 'Content-Type: application/octet-stream' --input "$file" | jq -er '.id')
    [[ $asset =~ ^[1-9][0-9]*$ ]]
    gh api "$api/assets/$asset" -H 'Accept: application/octet-stream' > "staged/$name"
done
bash docs/release-review/assets.sh staged "$MANIFEST"
python3 -B scripts/verify_owner.py --tag=v0.1.1 --object="$OBJECT"
gh api "$api/$id" | jq -er --arg sha "$GITHUB_SHA" --arg id "$id" '
    select(.draft == true and .prerelease == false and (.id | tostring) == $id
        and .tag_name == "v0.1.1" and .target_commitish == $sha and (.assets | length) == 6)
    | .assets | sort_by(.name)[] | select(.state == "uploaded")
    | (.digest | sub("^sha256:"; "")) + "  " + .name' > "$RUNNER_TEMP/digests"
(cd assets && LC_ALL=C sha256sum LICENSE SHA256SUMS THIRD_PARTY_NOTICES sbom.cdx.json standards-*.tar.gz standards_*.deb) |
    cmp - "$RUNNER_TEMP/digests"
gh api --method PATCH "$api/$id" -F draft=false |
    jq -e --arg id "$id" '(.id | tostring) == $id and .tag_name == "v0.1.1" and .draft == false' > /dev/null
printf 'release_id=%s\n' "$id" >> "$GITHUB_OUTPUT"
