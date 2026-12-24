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
    cargo deny --locked check advisories

licenses:
    cargo deny --locked check licenses sources

security: audit licenses
    gitleaks git . --redact --no-banner

docs:
    cargo doc --locked --no-deps

docs-check:
    RUSTDOCFLAGS="-D warnings" cargo doc --locked --no-deps

standards:
    cargo run --quiet --locked -- check

check: standards fmt-check lint build test docs-check coverage security

clean:
    cargo clean --profile dev
    cargo clean --profile release

release:
    cargo build --release --locked
