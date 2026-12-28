#!/usr/bin/env bats

setup() {
    script="$PWD/scripts/python-tools.sh"
    cd "$BATS_TEST_TMPDIR" || return
    mkdir -p target/tools target/python-audit/bin
    cat > target/tools/uv << 'SH'
#!/bin/bash
set -eu
[[ "$*" == "sync --locked --no-build --no-python-downloads --python "* ]]
echo "$UV_PROJECT_ENVIRONMENT $*" >> calls
exit "${SYNC_STATUS:-0}"
SH
    chmod +x target/tools/uv
}

@test "locked sync failures stop before any audit" {
    SYNC_STATUS=17 run bash "$script" setup
    [[ $status == 17 && $(< calls) == *"target/python sync "*"--only-group dev" ]]
}

@test "redirected environments stop before sync" {
    ln -s "$PWD" target/python
    run bash "$script" setup
    [[ $status != 0 && ! -e calls ]]
}

@test "audit requires all environments and keeps failures private" {
    export AUDIT_PYTHON=/fixture/python
    cat > target/python-audit/bin/pip-audit << 'SH'
#!/bin/bash
set -eu
[[ -z ${PIPAPI_PYTHON_LOCATION:-} ]]
echo "$*" >> audit-args
echo private-report >&2
if [[ $* == *"target/python-audit/lib/"* ]]; then
    exit "${SCAN_STATUS:-0}"
fi
SH
    chmod +x target/python-audit/bin/pip-audit
    run bash "$script" audit
    [[ $status != 0 && ! -e audit-args ]]
    mkdir -p target/{python,python-audit,tools/yaml}/lib/python3.12/site-packages
    export PIPAPI_PYTHON_LOCATION=/untrusted
    SCAN_STATUS=1 run bash "$script" audit
    [[ $status != 0 && $output == *blocked* && $output != *private-report* ]]
    : > audit-args
    bash "$script" audit
    [[ $(wc -l < audit-args) == 3 ]]
    [[ $(< calls) == *"--python /fixture/python --only-group audit"* ]]
    [[ $(< audit-args) == "--strict "* ]]
    for env in python python-audit tools/yaml; do
        [[ $(< audit-args) == *"--path target/$env/lib/python3.12/site-packages"* ]]
    done
}
