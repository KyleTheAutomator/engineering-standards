set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

default:
    @just --list

setup: python-setup
    cargo fetch --locked
    lefthook install

build:
    cargo build --locked

run:
    cargo run --locked

fmt:
    cargo fmt

fmt-check:
    cargo fmt --check

lint:
    cargo clippy --locked --all-targets -- -D warnings

test:
    cargo test --locked

coverage:
    cargo llvm-cov --locked --lcov --output-path target/coverage.info
    python3 scripts/coverage_gate.py

python-setup:
    bash scripts/python-tools.sh setup

python-check:
    target/python/bin/ruff format --check scripts tests
    target/python/bin/ruff check scripts tests
    target/python/bin/mypy --strict scripts tests
    target/python/bin/coverage erase
    target/python/bin/python -B -m coverage run -m pytest -q
    target/python/bin/coverage lcov -o target/python.info
    python3 -B scripts/coverage_gate.py --python

audit: python-setup
    bash scripts/python-tools.sh audit
    bash scripts/audit.sh

licenses:
    cargo deny --locked check licenses sources
    python3 scripts/dependencies.py

review-snapshot:
    python3 scripts/dependencies.py --write

gate-fixtures: python-check
    bats tests/bootstrap.bats tests/quality.bats tests/python-tools.bats tests/download.bats tests/evidence.bats
    node --test tests/formats.test.mjs
    bash tests/verify-git.sh
    bash tests/audit.sh

security: audit licenses
    gitleaks git . --redact --no-banner

docs:
    cargo doc --locked --no-deps

shell-check:
    git ls-files -z -- '*.sh' '*.bash' '*.bats' | xargs -0 -r shellcheck --
    git ls-files -z -- '*.sh' '*.bash' '*.bats' | xargs -0 -r shfmt -i 4 -ci -sr -d --

docs-check: build
    node scripts/quality/formats.mjs
    git ls-files -z -- '*.yaml' '*.yml' | xargs -0 -r yamllint --strict -c scripts/quality/yamllint.yaml --
    actionlint -config-file scripts/quality/actionlint.yaml
    git ls-files -z -- '*.md' | xargs -0 -r typos --
    git ls-files -z -- '*.md' | xargs -0 -r lychee --offline --include-fragments --no-progress --
    python3 -B scripts/docs.py
    RUSTDOCFLAGS="-D warnings" cargo doc --locked --no-deps

standards:
    cargo run --quiet --locked -- check

check: python-setup standards fmt-check lint build test shell-check gate-fixtures docs-check coverage security

clean:
    cargo clean --profile dev
    cargo clean --profile release

release: security
    cargo build --release --locked

extended: python-setup standards gate-fixtures licenses
    cargo run --locked -- doctor --trusted
    cargo test --release --locked
    git diff --exit-code --no-ext-diff -- bootstrap.sh templates scripts/quality Cargo.lock

candidate: security
    python3 -B scripts/candidate.py

review-patch $number:
    python3 -B scripts/review_patch.py "$number"

maintenance:
    python3 -B scripts/maintenance.py
