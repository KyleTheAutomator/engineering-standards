#!/usr/bin/env bash
# Read the exact promoted release. Never use a remote name until the full set matches.
set -euo pipefail
[[ $# == 2 && $2 =~ ^[1-9][0-9]*$ && $GITHUB_SHA =~ ^[a-f0-9]{40}$ ]]
[[ $GITHUB_REPOSITORY == KyleTheAutomator/engineering-standards && $MANIFEST =~ ^[a-f0-9]{64}$ ]]
dest=$1
api="repos/$GITHUB_REPOSITORY/releases"
[[ ! -e $dest.json && ! -L $dest.json ]]
mkdir -- "$dest"
gh api "$api/$2" > "$dest.json"
jq -ers --arg id "$2" --arg sha "$GITHUB_SHA" '
    def positive: type == "number" and . > 0 and . <= 9007199254740991 and . == floor;
    select(length == 1) | .[0] |
    select((.id | positive) and (.id | tostring) == $id and .tag_name == "v0.1.1"
        and .target_commitish == $sha and .draft == false and .prerelease == false
        and (.published_at | type == "string" and length > 0)) |
    .assets | select(type == "array" and (map(.id) | unique | length) == 6
        and (map(.name) | sort) == ["LICENSE","SHA256SUMS","THIRD_PARTY_NOTICES","sbom.cdx.json",
            "standards-0.1.1-linux-amd64.tar.gz","standards_0.1.1_amd64.deb"]
        and all(.[]; (.id | positive) and (.size | positive) and .state == "uploaded"
            and (.digest | test("^sha256:[a-f0-9]{64}\\z")))) |
    .[] | [.id,.name,.size,.digest] | @tsv' "$dest.json" |
    while IFS=$'\t' read -r id name size digest; do
        file="$dest/$name"
        gh api "$api/assets/$id" -H 'Accept: application/octet-stream' > "$file"
        [[ $(stat -c %s -- "$file") == "$size" ]]
        [[ $(sha256sum < "$file") == "${digest#sha256:}  -" ]]
    done
bash "$(dirname -- "$0")/assets.sh" "$dest" "$MANIFEST"
