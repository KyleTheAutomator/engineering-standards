#!/usr/bin/env bats

setup() {
    scripts=("$PWD/bootstrap.sh")
    if [[ -f "$PWD/templates/rust/bootstrap.sh" ]]; then
        scripts+=("$PWD/templates/rust/bootstrap.sh")
    fi

    # Never fall back to the host's curl, git, or network-capable installers.
    bin="$BATS_TEST_TMPDIR/bin"
    mkdir -p "$bin"
    local tool
    for tool in bash mkdir mktemp rm sha256sum cp; do
        ln -s "$(command -v "$tool")" "$bin/$tool"
    done
    cat > "$bin/fixture" << 'SH'
#!/bin/bash
set -eu
case "${0##*/}" in
    git)
        [[ "$*" == "rev-parse --show-toplevel" ]]
        echo "$ROOT"
        ;;
    uname) echo "$PLATFORM" ;;
    curl)
        echo request >>"$ROOT/requests"
        while [[ $# -gt 0 && "$1" != -o ]]; do shift; done
        [[ "$2" == "$TMPDIR/"* ]]
        printf 'partial archive' >"$2"
        exit "$TRANSFER_STATUS"
        ;;
    tar | install)
        echo unexpected >>"$ROOT/unsafe"
        exit 99
        ;;
esac
SH
    chmod +x "$bin/fixture"
    for tool in git uname curl tar install; do
        ln -s fixture "$bin/$tool"
    done
}

exercise() {
    local script=$1 platform=$2 transfer_status=$3
    root=$(mktemp -d "$BATS_TEST_TMPDIR/test project.XXXXXX")
    mkdir -p "$root/tmp"
    cp "$script" "$root/bootstrap.sh"
    mkdir -p "$root/scripts/quality"
    : > "$root/scripts/quality/requirements.txt"
    printf '{}' > "$root/scripts/quality/package.json"
    printf '{}' > "$root/scripts/quality/package-lock.json"
    if [[ ${4:-} == redirect ]]; then
        ln -s "$root/tmp" "$root/target"
    fi
    run env -i PATH="$bin" ROOT="$root" TMPDIR="$root/tmp" PLATFORM="$platform" \
        TRANSFER_STATUS="$transfer_status" bash "$root/bootstrap.sh"
    [[ ! -e "$root/unsafe" ]]
    [[ -z "$(ls -A "$root/tmp")" ]]
}

@test "unsupported architectures exit before creating tools or downloading" {
    local script
    for script in "${scripts[@]}"; do
        exercise "$script" "Linux aarch64" 0
        [[ "$status" -eq 1 ]]
        [[ ! -e "$root/requests" ]]
        [[ ! -e "$root/target" ]]
    done
}

@test "bad checksums stop before unpacking and remove the download" {
    local script
    for script in "${scripts[@]}"; do
        exercise "$script" "Linux x86_64" 0
        [[ "$status" -eq 1 ]]
        [[ "$output" == *FAILED* ]]
        [[ "$(< "$root/requests")" == request ]]
        [[ -z "$(ls -A "$root/target/tools")" ]]
    done
}

@test "an interrupted download propagates the curl failure and cleans up" {
    local script
    for script in "${scripts[@]}"; do
        exercise "$script" "Linux x86_64" 18
        [[ "$status" -eq 18 ]]
        [[ "$(< "$root/requests")" == request ]]
        [[ -z "$(ls -A "$root/target/tools")" ]]
    done
}

@test "redirected installation roots fail before downloads" {
    local script
    for script in "${scripts[@]}"; do
        exercise "$script" "Linux x86_64" 0 redirect
        [[ "$status" -eq 1 ]]
        [[ ! -e "$root/requests" ]]
    done
}
