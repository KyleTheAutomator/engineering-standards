#!/usr/bin/env bats

@test "shfmt rejects formatting drift" {
    run shfmt -i 4 -ci -sr -d <<< 'echo   hello'
    [[ "$status" -eq 1 ]]
}

@test "typos detects a spelling error" {
    run typos - <<< 'teh'
    [[ "$status" -eq 2 ]]
}

@test "offline links distinguish existing and missing anchors" {
    local file="$BATS_TEST_TMPDIR/index.md"
    printf '# Title\n\n[local](#title)\n' > "$file"
    lychee --offline --include-fragments --no-progress "$file"
    printf '[missing](#nowhere)\n' >> "$file"
    run lychee --offline --include-fragments --no-progress "$file"
    [[ "$status" -ne 0 ]]
}

@test "ShellCheck rejects an unquoted expansion" {
    run shellcheck -s bash - <<< "echo \$1"
    [[ "$status" -eq 1 && "$output" == *SC2086* ]]
}

@test "yamllint rejects a duplicate key" {
    run yamllint --strict -c scripts/quality/yamllint.yaml - <<< $'name: first\nname: second'
    [[ "$status" -eq 1 && "$output" == *key-duplicates* ]]
}

@test "release proposal stays inert and scopes elevated permissions" {
    [[ ! -e .github/workflows/release.yml && ! -e .github/workflows/release.yaml ]]
    file=docs/release-review/release.yml
    actionlint -config-file scripts/quality/actionlint.yaml "$file"
    node --input-type=commonjs - "$file" << 'NODE'
const assert = require('node:assert/strict');
const yaml = require('./target/tools/docs/node_modules/yaml');
const workflow = yaml.parse(require('node:fs').readFileSync(process.argv[2], 'utf8'));
const owner = yaml.parse(require('node:fs').readFileSync('.github/workflows/verify-owner.yml', 'utf8'));
assert.equal(owner['run-name'], 'Verify ${{ inputs.tag }} ${{ inputs.object }}');
assert.deepEqual(owner.permissions, {contents: 'read'});
assert.deepEqual(Object.keys(workflow.on), ['workflow_dispatch']);
assert.deepEqual(workflow.permissions, {contents: 'read'});
const {jobs} = workflow;
assert.deepEqual(Object.keys(jobs), ['verify', 'build', 'runtime', 'attest', 'publish', 'confirm']);
for (const [name, job] of Object.entries(jobs)) {
  assert.equal(job.if, "false && github.ref == 'refs/tags/v0.1.1'");
  for (const step of job.steps) if (step.uses) assert.match(step.uses, /^actions\/[a-z-]+@[0-9a-f]{40}$/);
  for (const [scope, access] of Object.entries(job.permissions)) {
    if (access !== 'read') assert.ok(['attest:id-token', 'attest:attestations', 'publish:contents'].includes(name+':'+scope));
  }
}
const steps = jobs.attest.steps;
assert.equal(steps.at(-2).run, 'bash docs/release-review/source.sh');
assert.match(steps.at(-1).uses, /^actions\/attest@/);
assert.equal(jobs.attest.environment, 'release');
assert.equal(jobs.publish.environment, 'release');
assert.deepEqual(jobs.attest.needs, ['build', 'runtime']);
assert.deepEqual(jobs.publish.needs, ['build', 'attest']);
assert.deepEqual(jobs.confirm.needs, ['build', 'publish']);
NODE
}

@test "release handoff rejects substitutions, extra files, links and rewritten checksums" {
    export LC_ALL=C
    local dir="$BATS_TEST_TMPDIR/assets" gate=docs/release-review/assets.sh
    mkdir "$dir"
    (
        cd "$dir"
        for item in LICENSE THIRD_PARTY_NOTICES sbom.cdx.json standards-0.1.1-linux-amd64.tar.gz standards_0.1.1_amd64.deb; do
            echo "$item" > "$item"
        done
        LC_ALL=C sha256sum -- * > SHA256SUMS
    )
    digest=$(sha256sum "$dir/SHA256SUMS" | cut -d' ' -f1)
    bash "$gate" "$dir" "$digest"
    touch "$dir/.extra"
    run bash "$gate" "$dir" "$digest"
    [[ $status != 0 ]]
    mv "$dir/.extra" "$BATS_TEST_TMPDIR/extra"
    mv "$dir/LICENSE" "$BATS_TEST_TMPDIR/real"
    ln -s ../real "$dir/LICENSE"
    run bash "$gate" "$dir" "$digest"
    [[ $status != 0 ]]
    mv "$dir/LICENSE" "$BATS_TEST_TMPDIR/link"
    echo changed > "$dir/LICENSE"
    run bash "$gate" "$dir" "$digest"
    [[ $status != 0 ]]
    (cd "$dir" && sha256sum LICENSE THIRD_PARTY_NOTICES sbom.cdx.json standards-* standards_* > SHA256SUMS)
    run bash "$gate" "$dir" "$digest"
    [[ $status != 0 ]]
}

@test "only verified draft bytes and release ID can reach promotion in a simulated run" {
    export LC_ALL=C
    export GITHUB_RUN_ID=14 GITHUB_RUN_ATTEMPT=1
    export GITHUB_ACTIONS=true GITHUB_REF=refs/tags/v0.1.1 OWNER_RUN=12
    export GITHUB_REPOSITORY=KyleTheAutomator/engineering-standards
    export GITHUB_WORKFLOW_REF="$GITHUB_REPOSITORY/.github/workflows/release.yml@$GITHUB_REF"
    export GITHUB_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa OBJECT=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
    export RUNNER_TEMP="$BATS_TEST_TMPDIR" GITHUB_OUTPUT="$BATS_TEST_TMPDIR/output"
    unset GH_TOKEN GITHUB_TOKEN
    cd "$RUNNER_TEMP"
    mkdir -p docs/release-review assets bin
    cp "$BATS_TEST_DIRNAME"/../docs/release-review/*.sh docs/release-review/
    for name in LICENSE THIRD_PARTY_NOTICES sbom.cdx.json standards-0.1.1-linux-amd64.tar.gz standards_0.1.1_amd64.deb; do
        echo "$name" > "assets/$name"
    done
    (cd assets && LC_ALL=C sha256sum -- * > SHA256SUMS)
    MANIFEST=$(sha256sum assets/SHA256SUMS | cut -d' ' -f1)
    export MANIFEST
    cat > bin/git << 'MOCK'
#!/bin/bash
echo "$GITHUB_SHA"
MOCK
    cat > bin/python3 << 'MOCK'
#!/bin/bash
[[ $CASE != stale ]]
MOCK
    cat > bin/gh << 'MOCK'
#!/bin/bash
set -eu
case "$1 $2" in
    'attestation verify')
        [[ $CASE != unsigned ]]
        digest=$(sha256sum "$3" | cut -d' ' -f1)
        invocation="https://github.com/$GITHUB_REPOSITORY/actions/runs/14/attempts/1"
        if [[ $CASE == wrong_run ]]; then invocation=old; fi
        if [[ $CASE == wrong_digest ]]; then digest=wrong; fi
        jq -n --arg inv "$invocation" --arg hash "$digest" --arg name "${3##*/}" '
          [{attestation:{bundle:{dsseEnvelope:{}}},verificationResult:{statement:{
            subject:[{name:$name,digest:{sha256:$hash}}],predicate:{runDetails:{metadata:{invocationId:$inv}}}}}}]' ;;
    'api --paginate')
        if [[ $CASE == duplicate ]]; then echo '[[{"tag_name":"v0.1.1"}]]'; else echo '[[]]'; fi ;;
    'api --method')
        [[ $3 == PATCH && $4 == "repos/$GITHUB_REPOSITORY/releases/7" && $6 == draft=false ]]
        touch promoted
        echo '{"id":7,"draft":false,"tag_name":"v0.1.1"}' ;;
    'api '*/actions/runs/12)
        jq -n --arg sha "$GITHUB_SHA" --arg oid "$OBJECT" --arg scenario "$CASE" '{
          display_title:("Verify v0.1.1 " + (if $scenario=="wrong_object" then "invalid" else $oid end)),
          head_sha:$sha,head_branch:"main",event:"workflow_dispatch",
          path:".github/workflows/verify-owner.yml",conclusion:"success"}' ;;
    'api '*/actions/workflows/*)
        jq -n --arg sha "$GITHUB_SHA" --arg result "$CASE"           '{workflow_runs:[{head_sha:$sha,conclusion:(if $result=="failed" then "failure" else "success" end)}]}' ;;
    'api '*/releases) echo '{"draft":true,"id":7}' ;;
    'api https://uploads.github.com/'*/releases/7/assets\?name=*)
        cp "$6" upload
        echo '{"id":10}' ;;
    'api '*/releases/assets/10)
        cat upload
        if [[ $CASE == tampered ]]; then echo changed; fi ;;
    'api '*/releases/7)
        (cd assets && LC_ALL=C sha256sum -- *) | jq -Rn --arg sha "$GITHUB_SHA" --arg test "$CASE" '
          {id:(if $test=="replaced" then 8 else 7 end),draft:true,prerelease:false,
           target_commitish:$sha,tag_name:"v0.1.1",assets:[inputs | split("  ") |
           {name:.[1],digest:("sha256:"+.[0]),state:"uploaded"}]}' ;;
    *) exit 2 ;;
esac
MOCK
    chmod +x bin/*
    export PATH="$PWD/bin:$PATH"
    for scenario in wrong_run wrong_digest wrong_object stale unsigned failed duplicate tampered replaced success; do
        run env CASE="$scenario" bash docs/release-review/publish.sh
        if [[ $scenario == success ]]; then
            [[ $status == 0 && -f promoted ]]
            grep -Fx release_id=7 "$GITHUB_OUTPUT"
        else
            [[ $status != 0 && ! -e promoted ]]
        fi
        if [[ -d staged ]]; then mv staged "staged-$scenario"; fi
    done
}
