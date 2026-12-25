#!/usr/bin/env bash
# Keep user-controlled titles and refs as data. Do not print submitted content.
set -euo pipefail

fail() {
    echo "$1" >&2
    exit 1
}

subject() {
    local pattern='^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([a-z0-9_-]+\))?!?: [^[:space:]]'
    [[ $1 =~ $pattern && $1 != *[[:cntrl:]]* && ${#1} -le 72 ]] ||
        fail 'Use a Conventional Commit subject of at most 72 characters.'
}

branch() {
    local pattern='^(feat|fix|docs|refactor|test|perf|security|build|ci|deps|chore|release|hotfix)/[a-z0-9]+(-[a-z0-9]+)*$'
    if [[ $1 == dependabot/* && $2 == 'dependabot[bot]' ]]; then
        return
    fi
    [[ $1 =~ $pattern ]] || fail 'Use a work-type prefix and lowercase kebab-case branch.'
}

paths() {
    local path
    while IFS= read -r -d '' path; do
        case "/${path,,}" in
            */.env.example | */.env.sample | */.env.template) ;;
            */.env | */.env.* | */.netrc | */.npmrc | */credentials.json | */id_rsa | */id_ed25519 | \
                *.pem | *.key | *.p12 | *.pfx | */target/* | */node_modules/* | */.venv/*)
                fail 'Remove private configuration, key material or generated artifacts from the change.'
                ;;
        esac
    done
}

files() {
    git -c core.whitespace=trailing-space diff --check --no-ext-diff "$@" -- > /dev/null ||
        fail 'Resolve whitespace errors or conflict markers.'
    git diff --no-ext-diff --name-only -z --diff-filter=ACMRTUXB "$@" -- | paths
}

case ${1:-} in
    staged) files --cached ;;
    subject) subject "$2" ;;
    message) subject "$(head -n 1 -- "$2")" ;;
    pr)
        [[ $2 =~ ^[0-9a-f]{40}$ && $3 =~ ^[0-9a-f]{40}$ ]] || fail 'Missing PR commit.'
        branch "$4" "$6"
        subject "$5"
        files "$2...$3"
        ;;
    main)
        subject "$(git log -1 --format=%s)"
        files HEAD^ HEAD
        ;;
    *) fail 'Expected staged, subject, message, pr, or main.' ;;
esac
