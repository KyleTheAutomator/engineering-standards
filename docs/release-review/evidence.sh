#!/usr/bin/env bash
# Offline custody of previously verified records. Never execute archived code.
set -euo pipefail
umask 077
export LC_ALL=C
unset TAR_OPTIONS GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES
shopt -s nullglob dotglob
gate=$(realpath -- "$(dirname -- "$0")/assets.sh")
assets=(LICENSE SHA256SUMS THIRD_PARTY_NOTICES sbom.cdx.json standards-0.1.1-linux-amd64.tar.gz standards_0.1.1_amd64.deb)
files=(source.bundle release.json run.json owner.json quality.json checks.json reviews.json approvals.json logs.zip)
for name in "${assets[@]}"; do
    files+=("assets/$name" "bundles/$name.jsonl")
done

# Match the archive to its pinned digest before parsing. Reject special entries,
# duplicate members and unexpected paths before extracting into private storage.
inspect() (
    cd "$work"
    printf '%s  record.tar\n' "$1" | sha256sum --strict -c - > /dev/null
    printf '%s\n' "${files[@]}" > expected
    tar --quoting-style=escape -tf record.tar | cmp - expected
    tar -tvf record.tar | awk '!/^-/ {exit 1}'
    mkdir data
    tar -xf record.tar --no-same-owner --no-same-permissions -C data
    cd data
    bash "$gate" assets "${2:-$(sha256sum assets/SHA256SUMS | cut -d' ' -f1)}" > /dev/null
    unzip -tqq logs.zip
    git init --bare -q --template= ../source
    git -C ../source bundle unbundle ../data/source.bundle > ../refs
    oid=$(awk '$2 == "refs/tags/v0.1.1" {print $1}' ../refs)
    [[ $oid =~ ^[0-9a-f]{40}$ && $(git -C ../source cat-file -t "$oid") == tag ]]
    sha=$(git -C ../source rev-parse "$oid^{commit}")
    run=$(jq -er '.id | select(type=="number" and . > 0 and . <= 9007199254740991 and . == floor)' run.json)
    invocation="https://github.com/KyleTheAutomator/engineering-standards/actions/runs/$run/attempts/1"
    jq -es --arg oid "$oid" --arg sha "$sha" '
        def success($name; $branch; $event):
            .path == (".github/workflows/"+$name+".yml") and .head_sha == $sha
            and .conclusion == "success" and .event == $event and .head_branch == $branch;
        .[0].id as $run | .[0].run_attempt == 1 and
        length == 6 and (.[0] | success("release";"v0.1.1";"workflow_dispatch")) and
        (.[1] | success("verify-owner";"main";"workflow_dispatch") and .display_title == ("Verify v0.1.1 "+$oid)) and
        (.[2] | success("ci";"main";"push")) and
        (.[3] | .total_count > 0 and .total_count == (.jobs | length) and all(.jobs[]; .run_id == $run and .conclusion=="success")) and
        (.[4] | type == "array") and
        (.[5] | type == "array" and length == 2 and all(.[];
            .state == "approved" and .user.login == "KyleTheAutomator" and [.environments[].name] == ["release"]))' \
        run.json owner.json quality.json checks.json reviews.json approvals.json > /dev/null
    jq -ers --arg sha "$sha" '
        select(length == 1) | .[0] |
        select((.id | type=="number" and . > 0 and . <= 9007199254740991 and . == floor)
            and .draft == false and .prerelease == false and .target_commitish == $sha
            and (.published_at | type == "string" and length > 0)
            and .tag_name == "v0.1.1" and (.assets|length) == 6) |
        .assets | sort_by(.name)[] | select(.state == "uploaded") |
        (.digest | sub("^sha256:";"")) + "  " + .name' release.json > ../digests
    (cd assets && sha256sum "${assets[@]}") | cmp - ../digests
    # Match subjects only. Verify signatures and builder identity independently.
    for name in "${assets[@]}"; do
        digest=$(sha256sum "assets/$name" | cut -d' ' -f1)
        jq -es --arg inv "$invocation" --arg digest "$digest" --arg name "$name" '
            length > 0 and all(.[]; .dsseEnvelope.payload | @base64d | fromjson |
            .predicate.runDetails.metadata.invocationId == $inv and
            any(.subject[]; .name == $name and .digest.sha256 == $digest))' "bundles/$name.jsonl" > /dev/null
    done
)

[[ $# == 4 && $1 == create && $4 =~ ^[0-9a-f]{64}$ ]] ||
    [[ $# == 3 && $1 == verify && $3 =~ ^[0-9a-f]{64}$ ]]
[[ $(realpath -s -- "$2") == "$(realpath -e -- "$2")" ]]
if [[ $1 == create ]]; then
    parent=$(realpath -e -- "$(dirname -- "$3")")
else
    parent=${TMPDIR:-/tmp}
fi
work=$(mktemp -d -- "$parent/evidence.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
if [[ $1 == verify ]]; then
    [[ -f $2 ]]
    cp -- "$2" "$work/record.tar"
    inspect "$3"
else
    (
        cd -- "$2"
        [[ -d assets && ! -L assets && -d bundles && ! -L bundles ]]
        entries=(* assets/* bundles/*)
        [[ ${#entries[@]} == $((${#files[@]} + 2)) ]]
        for file in "${files[@]}"; do
            [[ -s $file && -f $file && ! -L $file && $(stat -c %h "$file") == 1 ]]
        done
        tar --format=ustar --mtime=@0 --owner=0 --group=0 --mode=600 --no-recursion -cf "$work/record.tar" "${files[@]}"
    )
    digest=$(sha256sum < "$work/record.tar" | cut -d' ' -f1)
    inspect "$digest" "$4"
    ln -T -- "$work/record.tar" "$3"
    echo "$digest"
fi
