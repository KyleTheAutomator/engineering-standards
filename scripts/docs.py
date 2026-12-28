"""Check documentation contracts and rehearse fixed, offline Rust pilot examples."""

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from coverage_gate import baseline, git

COMMON = ("README.md", "AGENTS.md", "CHANGELOG.md")
PUBLIC = ("LICENSE", "SECURITY.md", "CONTRIBUTING.md")
THREAT = "docs/security/threat-model.md"
ANNOTATION = re.compile(r"(?:^|//[/!]?|/\*+|^\s*\*|#|--|<!--)\s*(?:TODO|FIXME|HACK)\b")
ISSUE = re.compile(r"(?:#|https://github\.com/[\w.-]+/[\w.-]+/issues/)[1-9]\d*\b")
MIGRATE = ("migrate", "--language", "rust", "--project", "cli")
EXAMPLES = {
    "cargo run --locked -- explain TEST-002": ("explain", "TEST-002"),
    "standards migrate --language rust --project cli --dry-run": (*MIGRATE, "--dry-run"),
    "standards migrate --language rust --project cli": MIGRATE,
    "standards diff": ("diff",),
    "standards check --json": ("check", "--json"),
}


def read(path: Path, *, allow_empty: bool = False) -> str:
    if path.is_symlink() or path.resolve() != path.absolute() or not path.is_file():
        raise ValueError(f"Required regular file missing: {path}")
    text = path.read_text(encoding="utf-8")
    if not allow_empty and not text.strip():
        raise ValueError(f"Empty file: {path}")
    return text


def required(pin: str, readme: str) -> list[str]:
    # standards check validates the complete TOML manifest before this gate.
    source = re.search(r"""^workflow\s*=\s*["'](source|pinned)["']""", pin, re.MULTILINE)
    projects = re.findall(r"""^project\s*=\s*["']([\w-]+)["']""", pin, re.MULTILINE)
    if not source or not projects:
        raise ValueError("Missing workflow or project declaration")
    paths = list(COMMON)
    if source[1] == "source" or not re.search(r"repository is private\b", readme, re.IGNORECASE):
        paths.extend(PUBLIC)
    elif not re.search(r"\blicen[cs](?:e|ing)\b", readme, re.IGNORECASE):
        raise ValueError("Document the private licensing policy")
    if set(projects) & {"mcp-server", "service", "web"}:
        paths.append(THREAT)
    return paths


def annotations(path: str, text: str) -> None:
    for number, line in enumerate(text.splitlines(), 1):
        for marker in ANNOTATION.finditer(line):
            if not ISSUE.search(line, marker.end()):
                raise ValueError(f"DOC-003 {path}:{number} needs a tracked issue reference")


def notes(text: str) -> list[str]:
    sections = re.findall(r"^## (.+)$", text, re.MULTILINE)
    if not sections or sections[0] != "[Unreleased]":
        raise ValueError("Start CHANGELOG.md with ## [Unreleased] after the title")
    for section in sections[1:]:
        release = re.fullmatch(r"\[\d+\.\d+\.\d+\] - (\d{4}-\d{2}-\d{2})", section)
        if not release:
            raise ValueError("Use dated SemVer release headings")
        date.fromisoformat(release[1])
    for heading in re.findall(r"^### (.+)$", text, re.MULTILINE):
        if heading not in {"Added", "Changed", "Deprecated", "Removed", "Fixed", "Security"}:
            raise ValueError("Unknown changelog category")
    active = re.split(r"^## ", text, flags=re.MULTILINE)[1]
    return re.findall(r"^- (\S.*)$", active, re.MULTILINE)


def changelog(base: str, current: str) -> None:
    entries = notes(current)
    paths = git("diff", "--name-only", "-z", "--no-ext-diff", base, "--").split("\0")
    if not any(p.startswith("src/") and p.endswith(".rs") for p in paths):
        return
    old = git("show", f"{base}:CHANGELOG.md") if git("ls-tree", base, "CHANGELOG.md") else ""
    if set(entries) - set(notes(old) if old else []):
        return
    # Exclude the synthetic GitHub merge commit. The eventual squash body must
    # preserve the reason so verification on main reaches the same decision.
    history = git(
        "log", "--no-merges", "--format=%(trailers:key=Changelog-Not-Needed)", f"{base}..HEAD"
    )
    if not re.search(r"^Changelog-Not-Needed:[ \t]+\S.*$", history, re.MULTILINE):
        raise ValueError(
            "DOC-002 add an Unreleased bullet or explain internal-only work "
            "with a Changelog-Not-Needed: reason commit trailer"
        )


def shell_examples(path: str, text: str) -> list[str]:
    commands: list[str] = []
    for block in re.findall(
        r"^```(?:sh|bash)\s*\n(.*?)^```[ \t]*$", text, re.MULTILINE | re.DOTALL
    ):
        # Parse only. No shell expansion, environment startup scripts or command evaluation.
        result = subprocess.run(
            ["/bin/bash", "--noprofile", "--norc", "-n"],
            check=False,
            input=block,
            text=True,
            capture_output=True,
            env={},
            timeout=5,
        )
        if result.returncode:
            raise ValueError(f"Invalid shell syntax in {path}")
        for line in block.splitlines():
            prefixes = ("standards ", "cargo run --locked -- ")
            if path == "README.md" and line.strip().startswith(prefixes):
                commands.append(line.strip())
    return commands


def rehearse(commands: list[str], source: bool, files: list[str]) -> None:
    if not source and not commands:
        return
    expected = list(EXAMPLES) if source else ["standards doctor"]
    if commands != expected:
        raise ValueError("README pilot commands differ from reviewed examples")
    tool = "target/debug/standards" if source else shutil.which("standards")
    if not tool:
        raise ValueError("Install the pinned standards executable")
    binary = Path(tool).resolve(strict=True)
    with TemporaryDirectory() as checkout:
        root = Path(checkout)
        for name in files:
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(read(Path(name)), encoding="utf-8")
        for args in EXAMPLES.values() if source else [("doctor",)]:
            result = subprocess.run(
                [str(binary), *args],
                check=False,
                cwd=root if source else Path.cwd(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                env={"PATH": os.environ["PATH"]},
                timeout=10,
                text=True,
            )
            if result.returncode:
                raise ValueError(f"Failed documented example: standards {args[0]}")
            if args[0] == "explain" and not result.stdout.startswith("TEST-002 "):
                raise ValueError("Wrong rule returned")
            if args[0] == "diff" and result.stdout.strip() != "No changes":
                raise ValueError("Unexpected drift after migration")
            if args[0] == "check" and json.loads(result.stdout).get("ok") is not True:
                raise ValueError("Missing success evidence")


def main() -> None:
    pin = read(Path("standards.toml"))
    readme = read(Path("README.md"))
    source = bool(re.search(r"""^workflow\s*=\s*["']source["']""", pin, re.MULTILINE))
    paths = required(pin, readme)
    for required_name in paths:
        read(Path(required_name))
    changelog(baseline(), read(Path("CHANGELOG.md")))
    commands: list[str] = []
    for name in git("ls-files", "-z").split("\0"):
        if not name:
            continue
        path = Path(name)
        if not path.is_symlink() and not path.exists():
            continue
        if path.suffix == ".md":
            examples = shell_examples(name, read(path))
            commands.extend(cmd for cmd in examples if source or cmd.startswith("standards "))
        if path.suffix in {
            ".rs",
            ".sh",
            ".py",
            ".go",
            ".ts",
            ".tsx",
            ".sql",
            ".mjs",
            ".bats",
            ".bash",
        }:
            annotations(name, read(path, allow_empty=True))
    files = [
        *paths,
        "standards.toml",
        "Cargo.toml",
        "Cargo.lock",
        "deny.toml",
        "Justfile",
        ".editorconfig",
        "bootstrap.sh",
        "lefthook.yml",
        ".github/workflows/ci.yml",
    ]
    if source:
        files.append(".github/workflows/rust-ci.yml")
    # Pinned doctor only inspects the real project, including its component directories.
    # Rehearse mutating source examples exclusively in the isolated copy.
    rehearse(commands, source, files if source else [])
    print("Documentation contracts and offline examples passed")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Documentation verification failed: {error}")
