"""Run against a disposable repository, including an actual zero-context diff."""

import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import coverage_gate
from coverage_gate import baseline, evaluate, git, parse

SCRIPT = Path(coverage_gate.__file__).resolve()


def record(path: str, hits: int, total: int, branches: int = 0) -> str:
    lines = "".join(f"DA:{n},{int(n <= hits)}\n" for n in range(1, total + 1))
    return (
        f"SF:{path}\n{lines}LF:{total}\nLH:{hits}\n"
        f"BRF:{5 if branches else 0}\nBRH:{branches}\nend_of_record\n"
    )


class Coverage(unittest.TestCase):
    def test_python_requires_all_scripts_and_branch_counters(self) -> None:
        git("update-ref", "refs/remotes/origin/main", self.base)
        Path("target").mkdir()
        Path("scripts").mkdir()
        path = "scripts/check.py"
        Path(path).write_text("check\n" * 10)
        for report, code in [
            (record("auth.rs", 1, 1, 5), "Coverage evidence unavailable"),
            (record(path, 10, 10), "Coverage evidence unavailable"),
            (record(path, 9, 10, 5), "1"),
            (record(path, 10, 10, 3), "1"),
            (record(path, 10, 10, 4), "0"),
        ]:
            Path("target/python.info").write_text(report)
            with (
                patch.object(sys, "argv", [str(SCRIPT), "--python"]),
                self.assertRaisesRegex(SystemExit, "^" + code),
            ):
                runpy.run_path(str(SCRIPT), run_name="__main__")

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)
        environment = patch.dict(
            os.environ,
            {"PATH": os.environ["PATH"], "HOME": directory.name, "GIT_CONFIG_NOSYSTEM": "1"},
            clear=True,
        )
        environment.start()
        self.addCleanup(environment.stop)
        git("init", "-q", "--template=", "--initial-branch=main")
        self.critical = {"auth.rs"}
        Path("auth.rs").write_text("guard\n" * 100)
        Path("lib.rs").write_text("old\n")
        git("add", ".")
        git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "baseline",
        )
        self.base = git("rev-parse", "HEAD")

    def test_changed_and_critical_independent_of_aggregate(self) -> None:
        Path("lib.rs").write_text("new\n" * 10)
        for hits, guard, ok in [(9, 100, True), (8, 100, False), (10, 99, False)]:
            report = record("auth.rs", guard, 100) + record("lib.rs", hits, 10)
            self.assertEqual(evaluate(report, self.critical, self.base), ok)

    def test_aggregate_and_branch_boundaries(self) -> None:
        for hits, branches, ok in [(70, 4, True), (69, 5, False), (90, 3, False)]:
            report = record("auth.rs", 100, 100) + record("lib.rs", hits, 100, branches)
            self.assertEqual(evaluate(report, self.critical, self.base), ok)

    def test_unavailable_evidence(self) -> None:
        for text in ["", "SF:auth.rs", record("auth.rs", 2, 1)]:
            with self.assertRaises(ValueError):
                parse(text)
        with self.assertRaises(ValueError):
            evaluate(record("lib.rs", 1, 1), self.critical, self.base)
        with (
            patch.dict(os.environ, GITHUB_EVENT_NAME="pull_request", COVERAGE_BASE=""),
            self.assertRaises(ValueError),
        ):
            baseline()
        with patch.dict(os.environ, COVERAGE_BASE=self.base):
            self.assertEqual(baseline(), self.base)
        with self.assertRaises(subprocess.CalledProcessError):
            git("merge-base", "unknown", "HEAD")

    def test_malformed_records_are_rejected(self) -> None:
        valid = "TN:fixture\n" + record("auth.rs", 1, 1)
        for malformed, reason in [
            ("SF:auth.rs\n" + valid, "unfinished"),
            (valid * 2, "duplicate file"),
            (valid.replace("DA:1,1", "DA:0,1"), "invalid line counters"),
            (valid.replace("DA:1,1", "DA:1,-1"), "invalid line counters"),
            (valid.replace("BRH:0", "BRH:1"), "invalid branch totals"),
        ]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                parse(malformed)
        with (
            patch.dict(os.environ, COVERAGE_BASE=self.base[:7]),
            self.assertRaisesRegex(ValueError, "full commit SHA"),
        ):
            baseline()

    def test_untracked_sources_require_changed_line_evidence(self) -> None:
        Path("src").mkdir()
        Path("src/new.rs").write_text("new\n" * 10)
        report = record("auth.rs", 100, 100)
        with self.assertRaisesRegex(ValueError, "unmeasured Rust sources"):
            evaluate(report, self.critical, self.base)
        for hits, ok in [(8, False), (9, True)]:
            self.assertEqual(
                evaluate(report + record("src/new.rs", hits, 10), self.critical, self.base), ok
            )

    def test_command_distinguishes_missing_evidence_and_failed_thresholds(self) -> None:
        git("update-ref", "refs/remotes/origin/main", self.base)
        Path("critical-lines.txt").write_text("auth.rs\n")
        Path("target").mkdir()
        for hits, code in [(None, "Coverage evidence unavailable"), (99, "1"), (100, "0")]:
            if hits is not None:
                Path("target/coverage.info").write_text(record("auth.rs", hits, 100))
            with self.subTest(hits=hits), self.assertRaisesRegex(SystemExit, "^" + code):
                runpy.run_path(str(SCRIPT), run_name="__main__")


if __name__ == "__main__":
    unittest.main()
