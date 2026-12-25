#!/usr/bin/env bash
set -euo pipefail
gate="$PWD/scripts/audit.sh"
fixture=$(mktemp -d)
trap 'rm -rf "$fixture"' EXIT
cd "$fixture"
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
mkdir -p db/crates/fixture
cat > db/crates/fixture/RUSTSEC-2026-0001.md << 'DB'
```toml
[advisory]
id = "RUSTSEC-2026-0001"
package = "fixture"
date = "2026-01-01"
cvss = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
[versions]
patched = [">=1.1.0"]
```

# Synthetic finding

Isolated test fixture.
DB
git init -q --template= db
git -C db add .
git -C db -c user.name=Fixture -c user.email=test@example.invalid commit -qm 'chore: fixture'
cat > Cargo.lock << 'LOCK'
version = 4

[[package]]
name = "fixture"
version = "1.0.0"
source = "registry+https://github.com/rust-lang/crates.io-index"
LOCK
# Replace network access with a local advisory database and the real scanner.
export REAL_AUDIT
REAL_AUDIT=$(command -v cargo-audit)
cat > cargo << 'STUB'
#!/usr/bin/env bash
set -euo pipefail
if [[ $1 == deny ]]; then
    exit 0
fi
exec "$REAL_AUDIT" "$@" --no-fetch --db "$PWD/db" --no-yanked
STUB
chmod 700 cargo
export PATH="$fixture:$PATH"
for impact in 'C:H/I:H/A:H' 'C:H/I:N/A:N'; do
    sed -i "s|/C:.*|/$impact\"|" db/crates/fixture/RUSTSEC-2026-0001.md
    if bash "$gate" > output 2>&1 || grep -Eq 'RUSTSEC|Synthetic finding' output; then
        echo 'Expected a redacted audit rejection' >&2
        exit 1
    fi
    grep -q 'Cargo Audit blocked' output
done
sed -i 's/version = "1.0.0"/version = "1.1.0"/' Cargo.lock
bash "$gate"
