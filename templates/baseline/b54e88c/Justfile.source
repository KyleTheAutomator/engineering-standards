set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

default:
    @just --list

setup:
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
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=scripts python3 tests/test_coverage.py
    cargo llvm-cov --locked --lcov --output-path target/coverage.info
    python3 scripts/coverage_gate.py

audit:
    bash scripts/audit.sh

licenses:
    cargo deny --locked check licenses sources
    python3 scripts/dependencies.py

review-snapshot:
    python3 scripts/dependencies.py --write

gate-fixtures:
    bash tests/verify-git.sh
    bash tests/audit.sh
    python3 -B tests/dependencies.py
    PYTHONPATH=scripts python3 -B tests/test_release.py

security: audit licenses
    gitleaks git . --redact --no-banner

docs:
    cargo doc --locked --no-deps

docs-check:
    RUSTDOCFLAGS="-D warnings" cargo doc --locked --no-deps

standards:
    cargo run --quiet --locked -- check

check: standards fmt-check lint build test gate-fixtures docs-check coverage security

clean:
    cargo clean --profile dev
    cargo clean --profile release

release: security
    cargo build --release --locked
