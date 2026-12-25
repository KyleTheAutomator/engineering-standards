#!/usr/bin/env bash
# Isolated commit metadata and file checks without installed hooks.
set -euo pipefail
gate="$PWD/scripts/verify-git.sh"
fixture=$(mktemp -d)
trap 'rm -rf "$fixture"' EXIT
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
git init -q --template= --initial-branch=main "$fixture"
cd "$fixture"
git config user.name Fixture
git config user.email test@example.invalid

reject() {
    if bash "$gate" "$@" > /dev/null 2>&1; then
        echo "unexpected success for $1" >&2
        exit 1
    fi
}

bash "$gate" subject 'feat(cli)!: add output formats'
reject subject 'not conventional'
reject subject 'feat: '
reject subject $'fix: reject\nmultiple lines'
reject subject "fix: $(printf '%068d' 1)"
# Mirror the aggregate job, which has no checkout. Verify its expression in the source repo.
workflow="$(dirname "$gate")/../.github/workflows/rust-ci.yml"
if [[ -f $workflow ]]; then
    grep -Fq '    needs: verify' "$workflow"
    grep -Fq '    if: always()' "$workflow"
    grep -Fq "run: test \"\${{ needs.verify.result }}\" = success" "$workflow"
fi
for state in skipped failure cancelled ''; do
    if test "$state" = success; then exit 1; fi
done

git commit -qm 'build: initialize' --allow-empty
base=$(git rev-parse HEAD)
echo 'sample=true' > .env.example
git add .
bash "$gate" staged
git commit -qm 'docs: add example'
head=$(git rev-parse HEAD)
pr() {
    bash "$gate" pr "$base" "$head" "$@"
}
pr feat/7-pilot 'docs: add example' fixture
pr dependabot/cargo/abc-1.0 'build(deps): bump abc' 'dependabot[bot]'
reject pr "$base" "$head" dependabot/cargo/abc-1.0 'build(deps): bump abc' fixture
reject pr "$base" "$head" BAD_NAME 'feat: title' fixture
reject pr "$base" "$head" fix/abc 'bad title' fixture
reject pr "$base" HEAD fix/abc 'feat: title' fixture
bash "$gate" main

printf 'bad whitespace \n' > example
git add example
reject staged
printf '%s\n' '<<<<<<< ours' > example
git add example
reject staged
echo safe > example
echo synthetic > 'private key.pem'
git add .
reject staged
git commit -qm 'chore: simulate local bypass'
reject pr "$base" "$(git rev-parse HEAD)" fix/abc 'feat: title' fixture
reject main
