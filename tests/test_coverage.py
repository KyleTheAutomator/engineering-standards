"""Run against a disposable repository, including an actual zero-context diff."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from coverage_gate import baseline, evaluate, git, parse


def record(path: str, hits: int, total: int, branches: int = 0) -> str:
    lines = "".join(f"DA:{n},{int(n <= hits)}\n" for n in range(1, total + 1))
    return (f"SF:{path}\n{lines}LF:{total}\nLH:{hits}\n"
            f"BRF:{5 if branches else 0}\nBRH:{branches}\nend_of_record\n")


class Coverage(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)
        git("init", "-q")
        self.critical = {"auth.rs"}
        Path("auth.rs").write_text("guard\n" * 100)
        Path("lib.rs").write_text("old\n")
        git("add", ".")
        git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "commit", "-qm", "baseline")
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
        with patch.dict(os.environ, GITHUB_EVENT_NAME="pull_request", COVERAGE_BASE=""):
            with self.assertRaises(ValueError):
                baseline()
        with patch.dict(os.environ, COVERAGE_BASE=self.base):
            self.assertEqual(baseline(), self.base)
        with self.assertRaises(subprocess.CalledProcessError):
            git("merge-base", "unknown", "HEAD")


if __name__ == "__main__":
    unittest.main()
