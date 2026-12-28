#!/usr/bin/env bash
# Read only from GitHub. Run from the reviewed tag checkout on the evidence host.
set -euo pipefail
umask 077
[[ $# == 6 && -f $6 && ! -L $6 ]]
for id in "${@:1:5}"; do [[ $id =~ ^[1-9][0-9]*$ ]]; done
[[ $OBJECT =~ ^[a-f0-9]{40}$ && $MANIFEST =~ ^[a-f0-9]{64}$ ]]
[[ -z ${GITHUB_ACTIONS:-} && -z $(git status --porcelain) ]]
export GITHUB_REPOSITORY=KyleTheAutomator/engineering-standards GITHUB_REF=refs/tags/v0.1.1
export GITHUB_RUN_ID=$1 GITHUB_RUN_ATTEMPT=1
GITHUB_SHA=$(git rev-parse HEAD)
export GITHUB_SHA
python3 -B - "$OBJECT" << 'PY'
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
from release_check import check_tag
check_tag(Path.cwd(), "v0.1.1", sys.argv[1])
PY

vault="$HOME/.local/share/engineering-standards/release-evidence"
[[ $(realpath -e "$vault") == "$vault" && -O $vault && $(stat -c %a "$vault") == 700 ]]
record="$vault/v0.1.1-$GITHUB_SHA-$1.tar"
[[ ! -e $record && ! -L $record ]]
work=$(mktemp -d "$vault/collect.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
api="repos/$GITHUB_REPOSITORY"
actions="$api/actions/runs"
gh api "$actions/$1" > "$work/run.json"
jq -e --arg id "$1" '(.id|tostring)==$id and .run_attempt==1 and .conclusion=="success"' "$work/run.json" > /dev/null
gh api "$actions/$1/jobs?per_page=100" > "$work/checks.json"
gh api "$actions/$1/approvals" > "$work/approvals.json"
gh api "$actions/$3" > "$work/owner.json"
gh api "$actions/$4" > "$work/quality.json"
gh api "$api/pulls/$5" | jq -e --arg sha "$GITHUB_SHA" '
    .merged == true and .base.ref == "main" and .merge_commit_sha == $sha' > /dev/null
gh api --paginate --slurp "$api/pulls/$5/reviews" | jq -e 'add // []' > "$work/reviews.json"
cp -- "$6" "$work/logs.zip"
git bundle create "$work/source.bundle" refs/tags/v0.1.1
dir=docs/release-review
bash "$dir/download.sh" "$work/assets" "$2"
mv "$work/assets.json" "$work/release.json"
bash "$dir/provenance.sh" "$work/assets" "$work/bundles" save
bash "$dir/provenance.sh" "$work/assets" "$work/bundles" replay
digest=$(bash "$dir/evidence.sh" create "$work" "$record" "$MANIFEST")
chmod 400 "$record"
bash "$dir/evidence.sh" verify "$record" "$digest"
printf '%s  %s\n' "$digest" "$record"
