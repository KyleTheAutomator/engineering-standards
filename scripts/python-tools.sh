#!/usr/bin/env bash
# Keep the test interpreter separate from the scanner and the hashed YAML tools.
set -euo pipefail
for path in target target/{python,python-audit,uv-cache,py-audit-cache,mypy,pytest,ruff}; do
    [[ ! -L "$path" ]] || exit 1
done

export UV_CACHE_DIR="$PWD/target/uv-cache"
sync_group() {
    UV_PROJECT_ENVIRONMENT="$PWD/target/$1" timeout 120 target/tools/uv sync \
        --locked --no-build --no-python-downloads --python "$2" --only-group "$3"
}

case ${1:-} in
    setup)
        sync_group python /usr/bin/python3 dev
        ;;
    audit)
        # The audit group requires Python 3.11+. Use a preinstalled hosted tool
        # on Ubuntu 22.04, where the system interpreter is still Python 3.10.
        scanner=${AUDIT_PYTHON:-}
        if [[ -z "$scanner" && -n ${RUNNER_TOOL_CACHE:-} ]]; then
            for executable in "$RUNNER_TOOL_CACHE"/Python/3.12.*/x64/bin/python3; do
                if [[ -x "$executable" ]]; then
                    scanner=$executable
                fi
            done
        fi
        sync_group python-audit "${scanner:->=3.11}" audit
        unset PIPAPI_PYTHON_LOCATION
        # pip-api keys distributions by name. Audit each environment independently.
        for env in target/python target/python-audit target/tools/yaml; do
            sites=("$env"/lib/python*/site-packages)
            [[ ${#sites[@]} == 1 && -d ${sites[0]} ]] || exit 1
            if ! timeout 90 target/python-audit/bin/pip-audit --strict --cache-dir target/py-audit-cache \
                --path "${sites[0]}" > /dev/null 2>&1; then
                echo "Python audit blocked verification for $env. Review the report privately." >&2
                exit 1
            fi
        done
        ;;
    *) exit 1 ;;
esac
