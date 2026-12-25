#!/usr/bin/env bash
# Linux x86_64. Verify upstream archives before unpacking individual executables.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
[[ $(uname -sm) == "Linux x86_64" ]] || exit 1
mkdir -p target/tools
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fetch() {
    local name=$1 sha=$2 url=$3
    curl --proto '=https' --proto-redir '=https' -fsSL --connect-timeout 5 --max-time 60 --retry 2 --retry-max-time 120 "$url" -o "$tmp/archive"
    echo "$sha  $tmp/archive" | sha256sum -c -
    if [[ "$name" == lefthook ]]; then
        cp "$tmp/archive" "$tmp/$name"
    else
        tar -xOzf "$tmp/archive" --wildcards --no-anchored "$name" > "$tmp/$name"
    fi
    install -m755 "$tmp/$name" "target/tools/$name"
}
fetch just c8f0c3c43a4ad4061857a491dce23427f2828f24cff2ebb6dd8d8024ba79a131 \
    https://github.com/casey/just/releases/download/1.60.0/just-1.60.0-x86_64-unknown-linux-musl.tar.gz
fetch lefthook 4c3fe083094aac832cd739a7bc66db729d176c4094b5a6440de122634504d7d7 \
    https://github.com/evilmartians/lefthook/releases/download/v2.3.3/lefthook_2.3.3_Linux_x86_64
fetch cargo-llvm-cov d01fe75620737e7319bedcee93cd3a44d312ed0c0702cff6d4ea3e1a1f98b482 \
    https://github.com/taiki-e/cargo-llvm-cov/releases/download/v0.9.4/cargo-llvm-cov-x86_64-unknown-linux-gnu.tar.gz
fetch cargo-deny f035cdae94653ba549241b4ef9e442b35649e9f7f5c1ee462381571763a9ff8c \
    https://github.com/EmbarkStudios/cargo-deny/releases/download/0.22.3/cargo-deny-0.22.3-x86_64-unknown-linux-musl.tar.gz
fetch gitleaks 551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb \
    https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
fetch cargo-audit 4f01c74ed84b2dffd0b1d37012a62cdf2a92c96e25bdf8eec7fcc0d4d3eb7811 \
    https://github.com/rustsec/rustsec/releases/download/cargo-audit/v0.23.0/cargo-audit-x86_64-unknown-linux-musl-v0.23.0.tgz
