#!/usr/bin/env bash
# Validate the closed asset set before processing any manifest entry.
set -euo pipefail
[[ $# == 2 && $2 =~ ^[0-9a-f]{64}$ ]]
cd -- "$1"
shopt -s nullglob dotglob
files=(*)
[[ ${#files[@]} == 6 ]]
payloads=(LICENSE THIRD_PARTY_NOTICES sbom.cdx.json standards-0.1.1-linux-amd64.tar.gz standards_0.1.1_amd64.deb)
for file in SHA256SUMS "${payloads[@]}"; do
    [[ -f $file && -s $file && ! -L $file ]]
done
printf '%s  SHA256SUMS\n' "$2" | sha256sum --strict -c -
sha256sum "${payloads[@]}" | cmp - SHA256SUMS
