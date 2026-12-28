"""Generate and inspect supplemental Linux Just recipes without executing project files."""

import argparse
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

OUTPUT = Path("profiles.just")
POLICY = "098f4b35184d3ac8c69c826fa348efcab6e0597a"


@dataclass(frozen=True)
class Language:
    files: tuple[str, ...]
    bootstrap: tuple[str, ...]
    verify: tuple[str, ...]


LANGUAGES = {
    "go": Language(
        ("go.mod", "go.sum"),
        ("go mod download", "go mod verify"),
        (
            "go mod tidy -diff",
            "go mod verify",
            'files=$(gofmt -l .) && test -z "$files"',
            'files=$(goimports -l .) && test -z "$files"',
            "go vet ./...",
            "golangci-lint run",
            "go test -race -cover ./...",
            "govulncheck ./...",
        ),
    ),
    "python": Language(
        ("pyproject.toml", "uv.lock"),
        ("uv sync --locked --no-python-downloads",),
        tuple(
            "uv run --locked --no-python-downloads " + check
            for check in (
                "ruff format --check .",
                "ruff check .",
                "mypy --strict .",
                "coverage run -m pytest",
                "coverage report --fail-under=85",
                "pip-audit --local",
            )
        ),
    ),
    "typescript": Language(
        ("package.json", "pnpm-lock.yaml", "tsconfig.json"),
        ("pnpm install --frozen-lockfile --ignore-scripts",),
        (
            "pnpm exec prettier --check .",
            "pnpm exec eslint . --max-warnings 0",
            "pnpm exec tsc --noEmit --strict --noUncheckedIndexedAccess --exactOptionalPropertyTypes",
            "pnpm exec vitest run --coverage --coverage.provider=v8",
            "pnpm audit",
        ),
    ),
    "bash": Language(
        (),
        ("shfmt --version", "shellcheck --version", "bats --version"),
        (
            "git ls-files -z -- '*.sh' '*.bash' '*.bats' | xargs -0 -r shfmt -i 4 -ci -sr -d --",
            "git ls-files -z -- '*.sh' '*.bash' '*.bats' | xargs -0 -r shellcheck --",
            "bats tests",
        ),
    ),
    "sql": Language(
        (".sqlfluff", "tests/sql.sh"),
        ("sqlfluff --version",),
        ("sqlfluff lint .", "bash tests/sql.sh"),
    ),
    "rust": Language(
        ("Cargo.toml", "Cargo.lock", "standards.toml", "Justfile"),
        ("cargo fetch --locked",),
        ("standards check", "just --justfile Justfile check"),
    ),
}

WORKLOADS = {
    "cli": "Installation, help, exit codes, diagnostics and recovery",
    "library": "Public API, error guarantees, examples and minimum versions",
    "desktop": "Permissions, XDG state and isolated session failure recovery",
    "mcp-server": "Tool schemas, trust boundaries, cancellation and malformed inputs",
    "service": "Deployment, authentication, deadlines, shutdown and recovery",
    "web": "Supported browsers, session protection and critical user flows",
}


def selection(field: str, choices: set[str]) -> list[str]:
    values = field.split(",")
    if len(set(values)) != len(values) or any(item not in choices for item in values):
        raise ValueError(f"unsupported or duplicate selection {field!r}")
    return sorted(values)


def parse(spec: str) -> tuple[str, list[str], list[str]]:
    fields = spec.split(":")
    if len(fields) != 3:
        raise ValueError("expected path:languages:workloads")
    path, languages, workloads = fields
    if path != "." and not all(
        re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", part) for part in path.split("/")
    ):
        raise ValueError(f"unsafe component path {path!r}")
    directory = Path(path)
    if directory.resolve(strict=True) != directory.absolute() or not directory.is_dir():
        raise ValueError(f"expected a real component directory at {path}")
    return path, selection(languages, set(LANGUAGES)), selection(workloads, set(WORKLOADS))


def plan(specs: list[str]) -> tuple[str, list[Path]]:
    notes = [
        f"# Supplemental profiles for policy {POLICY}",
        'set shell := ["bash", "-eu", "-o", "pipefail", "-c"]',
        "",
        "default:",
        "    @just --list --justfile profiles.just",
    ]
    bootstrap = ["", "bootstrap:"]
    verify = ["", "verify:"]
    inputs: list[Path] = []
    seen: set[str] = set()
    for path, languages, workloads in sorted(map(parse, specs)):
        if path in seen:
            raise ValueError(f"duplicate component {path}")
        seen.add(path)
        notes.append(f"\n# {path}:{','.join(languages)}:{','.join(workloads)}")
        prefix = f"    cd -- ./{path} && "
        for name in languages:
            language = LANGUAGES[name]
            inputs.extend(Path(path, item) for item in language.files)
            bootstrap.extend(prefix + cmd for cmd in language.bootstrap)
            verify.extend(prefix + cmd for cmd in language.verify)
        if set(workloads) & {"mcp-server", "service", "web"}:
            notes.append("# Document trust boundaries in docs/security/threat-model.md")
            inputs.append(Path(path, "docs/security/threat-model.md"))
        for workload in workloads:
            guide, test = f"docs/{workload}.md", f"tests/{workload}.sh"
            notes.append(f"# {guide} and {test} — {WORKLOADS[workload]}")
            inputs.extend((Path(path, guide), Path(path, test)))
            verify.append(prefix + "bash " + test)
    return "\n".join(notes + bootstrap + verify) + "\n", inputs


def publish(data: bytes) -> None:
    # A same-directory hard link publishes an entire file and never replaces a concurrent edit.
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        staged = Path(tmp, OUTPUT.name)
        staged.write_bytes(data)
        os.link(staged, OUTPUT)


def run(operation: str, specs: list[str]) -> None:
    text, inputs = plan(specs)
    if operation == "plan":
        print(text, end="")
        return
    data = text.encode("utf-8")
    if operation == "init" and not OUTPUT.exists() and not OUTPUT.is_symlink():
        publish(data)
        print(f"Created {OUTPUT}. Review required inputs and run check.")
        return
    if (
        OUTPUT.is_symlink()
        or not OUTPUT.is_file()
        or OUTPUT.stat().st_size != len(data)
        or OUTPUT.read_bytes() != data
    ):
        raise ValueError(f"{OUTPUT} drift or missing file. Compare plan and reconcile manually")
    if operation == "check":
        missing = [
            str(p)
            for p in inputs
            if p.resolve() != p.absolute() or not p.is_file() or not p.stat().st_size
        ]
        if missing:
            raise ValueError("missing, empty or linked inputs: " + ", ".join(missing))
    print("Profile layout matches. Run the reviewed recipes separately for native checks.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["plan", "init", "check"])
    parser.add_argument(
        "--component", action="append", required=True, metavar="PATH:LANGS:WORKLOADS"
    )
    args = parser.parse_args()
    try:
        run(args.operation, args.component)
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(f"Profile verification failed: {error}")


if __name__ == "__main__":
    main()
