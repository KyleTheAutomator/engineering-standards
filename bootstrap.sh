#!/usr/bin/env bash
# Linux x86_64. Verify upstream archives before unpacking individual executables.
set -euo pipefail
root=$(git rev-parse --show-toplevel)
cd "$root"
[[ $(uname -sm) == "Linux x86_64" ]] || exit 1
# Reject redirected installation paths before writing to the workspace.
for path in target target/tools target/npm-cache target/uv-cache target/tools/{yaml,docs,bats-1.14.0,node-v24.24.0-linux-x64}; do
    [[ ! -L "$path" ]] || exit 1
done
if [[ ${1:-} != links ]]; then
    [[ -f scripts/quality/requirements.txt ]] || exit 1
    for manifest in package{,-lock}.json; do
        [[ -f "scripts/quality/$manifest" && ! -L "target/tools/docs/$manifest" ]] || {
            echo "Check scripts/quality/$manifest and its installation destination" >&2
            exit 1
        }
    done
fi
mkdir -p target/tools
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
download() {
    local sha=$1 url=$2
    curl --proto '=https' --proto-redir '=https' -fsSL --connect-timeout 5 --max-time 60 --retry 2 --retry-max-time 120 "$url" -o "$tmp/archive"
    echo "$sha  $tmp/archive" | sha256sum -c -
}
fetch() {
    local name=$1
    download "$2" "$3"
    if [[ "$name" == lefthook || "$name" == shfmt ]]; then
        cp "$tmp/archive" "$tmp/$name"
    else
        tar -xOzf "$tmp/archive" --wildcards --no-anchored "$name" > "$tmp/$name"
    fi
    install -m755 "$tmp/$name" "target/tools/$name"
}
fetch lychee 73657a111819a30c47c08352896796f23d64e4eb2b3ed39b6d32149241566fc5 \
    https://github.com/lycheeverse/lychee/releases/download/lychee-v0.24.2/lychee-x86_64-unknown-linux-musl.tar.gz
if [[ ${1:-} == links ]]; then
    exit 0
fi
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
fetch shellcheck 11b3672390576d2dc9d7172d52d51a90f917100b07e0f840a1a96bcc6bc9294e \
    https://github.com/koalaman/shellcheck/releases/download/v0.12.0/shellcheck-v0.12.0.linux.x86_64.tar.gz
fetch uv 5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9 \
    https://github.com/astral-sh/uv/releases/download/0.14.0/uv-x86_64-unknown-linux-gnu.tar.gz
# Use the existing interpreter and wheel-only, hash-locked packages in a local environment.
export UV_CACHE_DIR="$PWD/target/uv-cache" UV_PYTHON_DOWNLOADS=never
timeout 30 target/tools/uv --no-config venv --no-python-downloads --allow-existing \
    --python /usr/bin/python3 target/tools/yaml
timeout 120 target/tools/uv --no-config pip sync --no-python-downloads --only-binary :all: \
    --python target/tools/yaml/bin/python --require-hashes scripts/quality/requirements.txt
ln -sfn yaml/bin/yamllint target/tools/yamllint

fetch shfmt f2492d84c0608cccadabf7b1f94f0b669352f17c5d19ecac5f1418b6835f5e41 \
    https://github.com/mvdan/sh/releases/download/v3.15.0/shfmt_v3.15.0_linux_amd64
fetch actionlint 8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8 \
    https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz
fetch typos e9f7ad767336661a22b4977e929bdb8fef3d3d1ddb630e0cace651058e762681 \
    https://github.com/crate-ci/typos/releases/download/v1.53.0/typos-v1.53.0-x86_64-unknown-linux-musl.tar.gz
download bb537b70b15b732f6d8827dd6578e3d8ce166636ce1f18ea9a074184fcce9177 \
    https://codeload.github.com/bats-core/bats-core/tar.gz/refs/tags/v1.14.0
tar -xzf "$tmp/archive" -C "$tmp"
bash "$tmp/bats-core-1.14.0/install.sh" "$PWD/target/tools/bats-1.14.0"
ln -sfn bats-1.14.0/bin/bats target/tools/bats

node_dir=node-v24.24.0-linux-x64
download e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17 \
    "https://nodejs.org/dist/v24.24.0/$node_dir.tar.xz"
tar -xJf "$tmp/archive" -C target/tools
ln -sfn "$node_dir/bin/node" target/tools/node
mkdir -p target/tools/docs
cp scripts/quality/package{,-lock}.json target/tools/docs/
timeout 180 target/tools/node "target/tools/$node_dir/lib/node_modules/npm/bin/npm-cli.js" \
    ci --ignore-scripts --prefix "$PWD/target/tools/docs" --cache "$PWD/target/npm-cache" \
    --no-fund --no-audit --fetch-retries=2 --fetch-timeout=30000
