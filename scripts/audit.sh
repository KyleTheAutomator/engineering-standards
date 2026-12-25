#!/usr/bin/env bash
# Do not echo scanner payloads to public logs. Treat tool failures as blocking.
set -euo pipefail
if ! version=$(cargo audit --version) || [[ $version != *" 0.23.0" ]]; then
    echo 'Run bootstrap.sh to install the pinned Cargo Audit.' >&2
    exit 1
fi
if ! cargo audit --json > /dev/null 2>&1; then
    echo 'Cargo Audit blocked verification. Review the report privately.' >&2
    exit 1
fi
if ! cargo deny --locked check advisories > /dev/null 2>&1; then
    echo 'Cargo Deny blocked verification. Review advisories privately.' >&2
    exit 1
fi
