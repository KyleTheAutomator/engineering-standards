#!/usr/bin/env bats

setup() {
    export LC_ALL=C
    gate="$BATS_TEST_DIRNAME/../docs/release-review/evidence.sh"
    cd "$BATS_TEST_TMPDIR" || return 1
    git init -q --template= -b main repo
    echo fixture > repo/log.txt
    git -C repo add log.txt
    git -C repo -c user.name=Fixture -c user.email=fixture@example.org -c commit.gpgsign=false commit -qm fixture --allow-empty
    git -C repo -c user.name=Fixture -c user.email=fixture@example.org -c tag.gpgsign=false tag -a v0.1.1 -m fixture
    sha=$(git -C repo rev-parse HEAD)
    oid=$(git -C repo rev-parse v0.1.1)
    mkdir -p input/assets input/bundles
    git -C repo bundle create ../input/source.bundle refs/tags/v0.1.1
    cd input || return 1
    git -C ../repo archive --format=zip -o ../input/logs.zip HEAD
    echo '[]' > reviews.json
    echo '{"total_count":1,"jobs":[{"run_id":1,"conclusion":"success"}]}' > checks.json
    jq -n '[range(2) | {state:"approved",user:{login:"KyleTheAutomator"},environments:[{name:"release"}]}]' > approvals.json
    for spec in 'run release v0.1.1 workflow_dispatch' 'owner verify-owner main workflow_dispatch' 'quality ci main push'; do
        read -r name path branch event <<< "$spec"
        jq -n --arg sha "$sha" --arg oid "$oid" --arg path "$path" --arg branch "$branch" --arg event "$event" '
            {id:1,run_attempt:1,conclusion:"success",head_branch:$branch,head_sha:$sha,event:$event,
             path:(".github/workflows/"+$path+".yml"),display_title:("Verify v0.1.1 "+$oid)}' > "$name.json"
    done
    cd assets || return 1
    for file in LICENSE THIRD_PARTY_NOTICES sbom.cdx.json standards-0.1.1-linux-amd64.tar.gz standards_0.1.1_amd64.deb; do
        echo "$file" > "$file"
    done
    sha256sum -- * > SHA256SUMS
    manifest=$(sha256sum SHA256SUMS | cut -d' ' -f1)
    sha256sum -- * | jq -Rn --argjson size "$(stat -c %s SHA256SUMS)" --arg sha "$sha" '
        {id:2,draft:false,prerelease:false,published_at:"2027-01-01T00:00:00Z",tag_name:"v0.1.1",target_commitish:$sha,
         assets:([inputs|split("  ")|{name:.[1],digest:("sha256:"+.[0]),state:"uploaded"}]
           | to_entries|map(.value+{id:(.key+1),size:(if .value.name=="SHA256SUMS" then $size else (.value.name|length)+1 end)}))}' > ../release.json
    for file in *; do
        digest=$(sha256sum "$file" | cut -d' ' -f1)
        jq -nc --arg d "$digest" --arg name "$file" '
            {dsseEnvelope:{payload:({
                predicate:{runDetails:{metadata:{invocationId:
                    "https://github.com/KyleTheAutomator/engineering-standards/actions/runs/1/attempts/1"}}},
                subject:[{name:$name,digest:{sha256:$d}}]}|@base64)}}' > "../bundles/$file.jsonl"
    done
    cd ../.. || return 1
}

reject() {
    run bash "$gate" create input record.tar "$manifest"
    [[ $status != 0 && ! -e record.tar ]]
}

@test "release evidence survives an offline round trip and cannot overwrite an existing record" {
    digest=$(bash "$gate" create input record.tar "$manifest")
    bash "$gate" verify record.tar "$digest"
    run bash "$gate" create input record.tar "$manifest"
    [[ $status != 0 ]]
    run bash "$gate" verify record.tar "$manifest"
    [[ $status != 0 ]]
    printf 'changed' >> record.tar
    run bash "$gate" verify record.tar "$digest"
    [[ $status != 0 ]]
}

@test "release evidence rejects missing, extra, linked and substituted files" {
    mv input/logs.zip logs.zip
    reject
    ln -s ../logs.zip input/logs.zip
    reject
    mv -T logs.zip input/logs.zip
    touch input/.extra
    reject
    mv input/.extra extra
    cp input/bundles/LICENSE.jsonl input/bundles/SHA256SUMS.jsonl
    reject
}

@test "release evidence rejects missing approval, stale identity, incomplete jobs and changed payload" {
    for item in 'approvals .[:1]' 'owner .display_title="stale"' 'quality .conclusion="failure"' 'checks .total_count=2' 'release .draft=true' \
        'release .id=0' 'checks .jobs[0].run_id=5' 'run .run_attempt=2'; do
        read -r name filter <<< "$item"
        mv "input/$name.json" original
        jq "$filter" original > "input/$name.json"
        reject
        mv original "input/$name.json"
    done
    printf 'changed' >> input/assets/LICENSE
    reject
}

@test "release evidence rejects attestations from another run of the same source" {
    sed -i 's/"id": 1,/"id": 2,/' input/run.json
    sed -i 's/"run_id":1,/"run_id":2,/' input/checks.json
    reject
}

@test "collector binds reviewed inputs and replays archived bundles before sealing" {
    unset GITHUB_ACTIONS GH_TOKEN GITHUB_TOKEN
    export HOME="$PWD/home" FIXTURE="$PWD/input" OBJECT="$oid" MANIFEST="$manifest"
    vault="$HOME/.local/share/engineering-standards/release-evidence"
    mkdir -p "$vault" bin repo/docs/release-review repo/.git/info
    chmod 700 "$vault"
    cp "$BATS_TEST_DIRNAME"/../docs/release-review/*.sh repo/docs/release-review/
    echo docs/ >> repo/.git/info/exclude
    cat > bin/python3 << 'MOCK'
#!/bin/bash
[[ $3 == "$OBJECT" ]]
MOCK
    cat > bin/gh << 'MOCK'
#!/bin/bash
set -eu
case "$1 $2" in
    'attestation verify')
        name=${3##*/}
        if [[ $4 == --bundle ]]; then cmp "$5" "$FIXTURE/bundles/$name.jsonl"; fi
        jq '[{attestation:{bundle:.},verificationResult:{statement:(.dsseEnvelope.payload|@base64d|fromjson)}}]' "$FIXTURE/bundles/$name.jsonl" ;;
    'api --paginate') echo '[[]]' ;;
    'api '*/pulls/5) jq -n --arg sha "$GITHUB_SHA" '{merged:true,base:{ref:"main"},merge_commit_sha:$sha}' ;;
    'api '*/runs/1) cat "$FIXTURE/run.json" ;;
    'api '*/runs/3) cat "$FIXTURE/owner.json" ;;
    'api '*/runs/4) cat "$FIXTURE/quality.json" ;;
    'api '*/runs/1/jobs*) cat "$FIXTURE/checks.json" ;;
    'api '*/runs/1/approvals) cat "$FIXTURE/approvals.json" ;;
    'api '*/releases/2) cat "$FIXTURE/release.json" ;;
    'api '*/releases/assets/*) cat "$FIXTURE/assets/$(jq -r --argjson id "${2##*/}" '.assets[]|select(.id==$id)|.name' "$FIXTURE/release.json")" ;;
    *) exit 2 ;;
esac
MOCK
    chmod +x bin/*
    export PATH="$PWD/bin:$PATH"
    cd repo
    run bash docs/release-review/retain.sh 1 2 3 4 5 "$FIXTURE/logs.zip"
    [[ $status == 0 ]]
    record="$vault/v0.1.1-$sha-1.tar"
    [[ $(stat -c %a "$record") == 400 ]]
    bash "$gate" verify "$record" "$(sha256sum < "$record" | cut -d' ' -f1)"
    run bash docs/release-review/retain.sh 1 2 3 4 5 "$FIXTURE/logs.zip"
    [[ $status != 0 ]]
}
