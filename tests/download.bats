#!/usr/bin/env bats

setup() {
    export LC_ALL=C GITHUB_REPOSITORY=KyleTheAutomator/engineering-standards
    export GITHUB_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    unset GH_TOKEN GITHUB_TOKEN
    cd "$BATS_TEST_TMPDIR" || return 1
    mkdir bin assets
    cat > bin/gh << 'MOCK'
#!/bin/bash
set -eu
[[ $1 == api ]]
api="repos/$GITHUB_REPOSITORY/releases"
if [[ $2 == "$api/7" ]]; then
    cat release.json
else
    [[ $2 == "$api/assets/"* && $3 == -H && $4 == 'Accept: application/octet-stream' ]]
    cat "blob-${2##*/}"
fi
MOCK
    chmod +x bin/gh
    export PATH="$PWD/bin:$PATH"
    for item in LICENSE THIRD_PARTY_NOTICES sbom.cdx.json standards-0.1.1-linux-amd64.tar.gz standards_0.1.1_amd64.deb; do
        echo "$item" > "assets/$item"
    done
    (cd assets && sha256sum -- * > SHA256SUMS)
    MANIFEST=$(sha256sum assets/SHA256SUMS | cut -d' ' -f1)
    export MANIFEST
    local id=100 file
    for file in assets/*; do
        cp "$file" "blob-$id"
        jq -n --arg name "${file##*/}" --argjson id "$id" --argjson size "$(stat -c %s "$file")" \
            --arg digest "sha256:$(sha256sum "$file" | cut -d' ' -f1)" \
            '{name:$name,id:$id,size:$size,state:"uploaded",digest:$digest}'
        id=$((id + 1))
    done | jq -s --arg sha "$GITHUB_SHA" '{id:7,draft:false,prerelease:false,tag_name:"v0.1.1",
        published_at:"2026-12-28T00:00:00Z",target_commitish:$sha,assets:reverse}' > release.json
    gate="$BATS_TEST_DIRNAME/../docs/release-review/download.sh"
}

@test "download verifies the published release by ID and preserves full metadata" {
    bash "$gate" downloaded 7
    diff -r assets downloaded
    cmp release.json downloaded.json
    run bash "$gate" downloaded 7
    [[ $status != 0 ]]
}

@test "download rejects stale releases, unsafe names, duplicate IDs and altered digests" {
    cp release.json original
    local index=0 mutation
    for mutation in '.id=8' '.tag_name="v0.1.2"' '.draft=true' '.prerelease=true' '.published_at=null' \
        '.target_commitish="other"' '.assets[1].id=.assets[0].id' '.assets[0].id="105"' \
        '.assets[0].name="../escape"' '.assets[0].state="new"' '.assets[0].size+=1' \
        '.assets[1].digest=.assets[0].digest' 'del(.assets[0])'; do
        jq "$mutation" original > release.json
        run bash "$gate" "rejected-$index" 7
        [[ $status != 0 && ! -e escape ]]
        index=$((index + 1))
    done
}

@test "download rejects untrusted manifests and modified response bytes" {
    run env MANIFEST=0000000000000000000000000000000000000000000000000000000000000000 bash "$gate" untrusted 7
    [[ $status != 0 ]]
    printf 'changed\n' > blob-100
    run bash "$gate" altered 7
    [[ $status != 0 ]]
}
