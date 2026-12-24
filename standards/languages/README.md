# Language profiles

Use supported LTS versions or stable where LTS is unavailable. Pin development and CI toolchains,
document the minimum and obtain approval for prereleases. Use Linux first, primarily Ubuntu LTS.
Keep native conventions. Each profile applies to the corresponding files in mixed projects.

## RUST-001 — Systems, CLIs, desktops and MCP

Use Cargo with Cargo.lock and locked verification. Use snake_case functions and modules, PascalCase
types and UPPER_SNAKE_CASE constants. Use rustfmt, Clippy with denied warnings, Rustdoc, native
tests and cargo-llvm-cov. Apply cargo-audit and cargo-deny. Forbid unsafe code by default. Avoid
unchecked conversions, unwrap, expect and panic paths in production. Model domains with types,
enums, Result and Option. Prefer thiserror for typed errors and anyhow at application boundaries
where useful. Consider tracing, Tokio for async I/O, Rayon for CPU work, proptest and cargo-fuzz.

## GO-001 — Services and infrastructure

Use modules, go.mod and go.sum. Use lowercase packages, idiomatic mixed case and export deliberately.
Use gofmt, goimports, go vet, golangci-lint, native testing, coverage, race testing, fuzzing and
govulncheck. Document exports. Use concrete types, small interfaces, wrapped explicit errors, contexts,
slog and bounded goroutines. Restrict any and unsafe operations.

## PY-001 — Automation and data

Use uv and uv.lock, Ruff, strict mypy, pytest, coverage.py and pip-audit. Use snake_case, PascalCase
types, uppercase constants, typed signatures, Google-style docstrings, specific chained exceptions,
context managers and logging. Avoid unbounded Any. Use Hypothesis for suitable properties.

## TS-001 — Web applications and extensions

Use pnpm and pnpm-lock.yaml, Prettier, ESLint, TypeScript strict, noUncheckedIndexedAccess and
exactOptionalPropertyTypes. Use camelCase values, PascalCase types, kebab-case modules, TSDoc,
Vitest with V8 coverage and pnpm audit. Validate runtime data. Narrow unknown errors. Avoid any,
non-null assertions and suppression. Consider Pino, Playwright and fast-check.

## SH-001 — Simple shell automation

Use shfmt, ShellCheck and Bats. Quote expansions, check status explicitly, use appropriate strict
settings and write diagnostics to stderr. Document prerequisites and functions. Avoid eval.

## SQL-001 — Data operations

Use SQLFluff with the target dialect and isolated integration tests. Check migration compatibility,
query parameterization and transactions.

## CODE-003 — Supporting formats

Use EditorConfig, Prettier for Markdown, JSON and YAML, markdownlint, yamllint, Taplo for TOML and
applicable JSON schemas. Prefer typos, Lychee, actionlint, Gitleaks and appropriate artifact scanners.
Keep VS Code settings portable and optional.
