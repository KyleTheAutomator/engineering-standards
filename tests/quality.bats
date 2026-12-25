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
