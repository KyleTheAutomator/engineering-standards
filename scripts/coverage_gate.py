"""Check LLVM and coverage.py LCOV reports independently against TEST-002."""

import os
import re
import subprocess
import sys
from pathlib import Path


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], text=True, timeout=30, stderr=subprocess.PIPE
    ).strip()


def baseline() -> str:
    ref = os.getenv("COVERAGE_BASE") or "origin/main"
    if os.getenv("GITHUB_EVENT_NAME") == "pull_request" and not os.getenv("COVERAGE_BASE"):
        raise ValueError("PR base SHA required")
    if ref != "origin/main" and not re.fullmatch("[a-f0-9]{40}", ref):
        raise ValueError("COVERAGE_BASE must be a full commit SHA")
    return git("merge-base", ref, "HEAD")


def added(path: str, base: str) -> set[int]:
    if not git("ls-files", "--", path):
        return set(range(1, len(Path(path).read_bytes().splitlines()) + 1))
    patch = git("diff", "--no-color", "--no-ext-diff", "--no-textconv", "-U0", base, "--", path)
    result: set[int] = set()
    for start, count in re.findall(r"^@@ -[0-9,]+ \+(\d+)(?:,(\d+))? @@", patch, re.MULTILINE):
        result.update(range(int(start), int(start) + int(count or 1)))
    return result


def parse(report: str) -> tuple[dict[str, dict[int, bool]], dict[str, int]]:
    # LLVM counts overlapping functions separately in LF/LH. DA has physical lines.
    files: dict[str, dict[int, bool]] = {}
    totals = dict.fromkeys(["LF", "LH", "BRF", "BRH"], 0)
    record: dict[str, int] = {}
    name = ""
    for row in report.splitlines():
        key, _, value = row.partition(":")
        if key == "SF":
            if name:
                raise ValueError("unfinished LCOV record")
            name = str(Path(value).resolve(strict=True).relative_to(Path.cwd()))
            if name in files:
                raise ValueError(f"duplicate file {name}")
            files[name] = {}
        elif key == "DA":
            line, hits, *_ = value.split(",")
            if int(line) < 1 or int(hits) < 0:
                raise ValueError("invalid line counters")
            files[name][int(line)] = int(hits) > 0
        elif key in totals:
            record[key] = int(value)
        elif key == "end_of_record":
            if not 0 <= record["LH"] <= record["LF"] or not files[name]:
                raise ValueError("invalid line totals")
            if not 0 <= record["BRH"] <= record["BRF"]:
                raise ValueError("invalid branch totals")
            for field, number in record.items():
                totals[field] += number
            name, record = "", {}
    if name or not totals["LF"]:
        raise ValueError("incomplete coverage report")
    return files, totals


def measure(label: str, hits: int, total: int, minimum: int) -> bool:
    print(f"{label}: {hits}/{total} ({100 * hits / total:.2f}%, minimum {minimum}%)")
    return hits * 100 >= total * minimum


def evaluate(report: str, critical: set[str], base: str, *, python: bool = False) -> bool:
    files, totals = parse(report)
    if not critical or not critical <= files.keys():
        raise ValueError("missing or unmeasured critical file")
    sources = {str(p) for p in Path("src").rglob("*.rs")}
    if python:
        if not totals["BRF"] or files.keys() != critical:
            raise ValueError("expected Python branch evidence and exact script inventory")
    elif sources - files.keys():
        raise ValueError(f"unmeasured Rust sources: {sorted(sources - files.keys())}")

    passed = measure("Overall", totals["LH"], totals["LF"], 85)
    if totals["BRF"]:
        passed &= measure("Branches", totals["BRH"], totals["BRF"], 80)
    else:
        print("Branches: unsupported (no instrumented branches)")
    changes: list[bool] = []
    for path, lines in files.items():
        if path in critical:
            passed &= measure(f"Critical {path}", sum(lines.values()), len(lines), 100)
        changes.extend(lines[n] for n in added(path, base) & lines.keys())
    if changes:
        passed &= measure("Changed", sum(changes), len(changes), 90)
    else:
        print("Changed: no changed executable lines")
    return passed


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--python"]:
            inventory = {str(path) for path in Path("scripts").rglob("*.py")}
            result = evaluate(
                Path("target/python.info").read_text(), inventory, baseline(), python=True
            )
        else:
            inventory = set(Path("critical-lines.txt").read_text().splitlines())
            result = evaluate(Path("target/coverage.info").read_text(), inventory, baseline())
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Coverage evidence unavailable: {error}")
    sys.exit(0 if result else 1)
