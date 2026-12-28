"""Exercise patch triage against isolated Git commits and simulated GitHub API evidence."""

import io
import json
import os
import runpy
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import eligibility as gate
from dependencies import REGISTRY, SNAPSHOT


def report(base: str, head: str) -> dict[str, Any]:
    repo = {"full_name": gate.REPO}
    return {
        "pr": {
            "number": 4,
            "state": "open",
            "draft": False,
            "mergeable_state": "clean",
            "user": {"login": "dependabot[bot]"},
            "labels": [],
            "base": {"repo": repo, "ref": "main", "sha": base},
            "head": {"repo": repo, "ref": "dependabot/cargo/itoa-1.0.20", "sha": head},
        },
        "run": {
            "id": 22,
            "event": "pull_request",
            "status": "completed",
            "conclusion": "success",
            "repository": repo,
            "head_sha": head,
            "path": ".github/workflows/ci.yml",
            "pull_requests": [{"number": 4, "base": {"sha": base}, "head": {"sha": head}}],
        },
        "jobs": {
            "total_count": 4,
            "jobs": [
                {
                    "name": name,
                    "status": "completed",
                    "conclusion": "success",
                    "head_sha": head,
                    "run_id": 22,
                }
                for name in sorted(gate.JOBS)
            ],
        },
    }


def snapshot(version: str) -> str:
    crate = f"itoa@{version}"
    rows = [
        [crate, "MIT", "a" * 64, [], [], []],
        ["fixture@1.0.0", "MIT", "workspace", [], [], [f"{crate}:normal"]],
    ]
    return "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows)


def lock(version: str, digest: str) -> str:
    return f'''version = 4

[[package]]
name = "itoa"
version = "{version}"
source = "{REGISTRY}"
checksum = "{digest * 64}"
'''


class EligibilityTests(unittest.TestCase):
    def test_only_single_patch(self) -> None:
        old = lock("1.0.19", "a")
        new = lock("1.0.20", "b")
        self.assertEqual(gate.patch(old, new), ("itoa", "1.0.19", "1.0.20"))
        for version in ["2.0.0", "1.1.0", "1.0.18", "1.0.19", "1.0.20-alpha", "1.0.20+local"]:
            with self.subTest(version=version), self.assertRaises(ValueError):
                gate.patch(old, lock(version, "b"))
        for invalid in [
            new + new,
            new + 'dependencies = ["new"]\n',
            new.replace(REGISTRY, "git+https://example.invalid"),
            lock("1.0.20", "a"),
        ]:
            with self.assertRaises(ValueError):
                gate.patch(old, invalid)
        for name in ["libc", "openssl", "unknown"]:
            with self.assertRaises(ValueError):
                gate.patch(old.replace("itoa", name), new.replace("itoa", name))

    def test_inventory_rejects_graph_license_notice_features_and_hooks(self) -> None:
        before, after = snapshot("1.0.19"), snapshot("1.0.20")
        for invalid in [
            after + after,
            after.replace("MIT", "GPL-3.0"),
            after.replace("a" * 64, "b" * 64),
            after.replace(":normal", ":build"),
            after.replace("[],[]", '["std"],[]'),
            after.replace("[],[]", '[],["proc-macro"]'),
            after.replace("[],[]", '[],["custom-build"]'),
            before,
        ]:
            with self.assertRaises(ValueError):
                gate.graph(before, invalid, "itoa", "1.0.19", "1.0.20")

    def test_unreviewed_base_graph_blocks_updates(self) -> None:
        before = snapshot("1.0.19")
        for old in (before.replace("MIT", "unknown"), before.replace("a" * 64, "missing")):
            with self.assertRaisesRegex(ValueError, "manual review|missing notice"):
                gate.graph(old, old.replace("1.0.19", "1.0.20"), "itoa", "1.0.19", "1.0.20")

    def test_oversized_input_fails_before_parsing(self) -> None:
        with (
            patch.object(sys, "argv", ["eligibility", "a" * 40, "b" * 40]),
            patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(b" " * 1_048_577))),
            patch("json.loads") as parse,
            self.assertRaisesRegex(SystemExit, "manual review"),
        ):
            runpy.run_module("eligibility", run_name="__main__")
        parse.assert_not_called()

    def test_missing_stale_or_unsuccessful_checks(self) -> None:
        for value in ["failure", "cancelled", "skipped", None]:
            evidence = report("base", "head")
            evidence["jobs"]["jobs"][0]["conclusion"] = value
            with self.assertRaises(ValueError):
                gate.checks(evidence, "base", "head")
        for path, bad in [
            (("pr", "labels"), [{"name": "exception"}]),
            (("pr", "draft"), True),
            (("pr", "user", "login"), "other"),
            (("pr", "head", "sha"), "stale"),
            (("run", "pull_requests", 0, "base", "sha"), "stale"),
            (("run", "head_sha"), "stale"),
            (("run", "path"), "fork.yml"),
            (("jobs", "jobs", 0, "head_sha"), "stale"),
            (("jobs", "jobs", 0, "run_id"), 21),
            (("jobs", "jobs", 0, "name"), "unrelated"),
            (("jobs", "total_count"), 5),
        ]:
            evidence = report("base", "head")
            target: Any = evidence
            for part in path[:-1]:
                target = target[part]
            target[path[-1]] = bad
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.checks(evidence, "base", "head")

    def test_ambiguous_evidence(self) -> None:
        with self.assertRaises(ValueError):
            json.loads('{"pr":1,"pr":2}', object_pairs_hook=gate.unique_fields)

    def test_real_git_objects_only(self) -> None:
        self.isolated_fixture(False)

    def test_exception_on_base_blocks_patch(self) -> None:
        self.isolated_fixture(True)

    def isolated_fixture(self, exception: bool) -> None:
        with TemporaryDirectory() as root:
            cwd = Path.cwd()
            os.chdir(root)
            try:
                self.fixture(exception)
            finally:
                os.chdir(cwd)

    def fixture(self, exception: bool) -> None:
        def git(*args: str) -> str:
            return subprocess.check_output(
                ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
                text=True,
                env={
                    "PATH": os.environ["PATH"],
                    "GIT_CONFIG_GLOBAL": "/dev/null",
                    "GIT_CONFIG_NOSYSTEM": "1",
                },
                timeout=10,
            ).strip()

        git("init", "-q", "--template=", "--initial-branch=main", "--object-format=sha1")
        SNAPSHOT.parent.mkdir()
        if exception:
            Path(".standards").mkdir()
            Path(".standards/exceptions.toml").write_text("[[exception]]")
        for version, digest in [("1.0.19", "a"), ("1.0.20", "b")]:
            Path("Cargo.lock").write_text(lock(version, digest))
            SNAPSHOT.write_text(snapshot(version))
            git("add", ".")
            git("commit", "-qm", "test: snapshot")
        base, head = git("rev-parse", "HEAD^"), git("rev-parse", "HEAD")
        if exception:
            with self.assertRaisesRegex(ValueError, "exception"):
                gate.evaluate(base, head, report(base, head))
            return
        Path("Cargo.lock").write_text("ignored working tree change")
        self.assertIn("itoa", gate.evaluate(base, head, report(base, head)))
        for data, expected in [(report(base, head), 0), ({}, 1)]:
            result = subprocess.run(
                [sys.executable, "-B", gate.__file__, base, head],
                check=False,
                text=True,
                input=json.dumps(data),
                capture_output=True,
                timeout=15,
            )
            self.assertEqual(result.returncode, expected, result.stderr)
        for invalid in [base[:7], "HEAD", "--help", head]:
            with self.assertRaises(ValueError):
                gate.evaluate(invalid, head, report(invalid, head))
        git("update-index", "--chmod=+x", str(SNAPSHOT))
        git("commit", "-qm", "test: mode change")
        mode = git("rev-parse", "HEAD")
        with self.assertRaises(ValueError):
            gate.evaluate(base, mode, report(base, mode))
        git("update-index", "--chmod=-x", str(SNAPSHOT))
        Path("Cargo.lock").write_bytes(b" " * 1_048_577)
        git("add", "Cargo.lock")
        git("commit", "-qm", "test: oversized lock")
        oversized = git("rev-parse", "HEAD")
        with self.assertRaisesRegex(ValueError, "oversized"):
            gate.evaluate(base, oversized, report(base, oversized))
        Path("Cargo.toml").write_text("unreviewed")
        git("add", "Cargo.toml")
        git("commit", "-qm", "test: manifest drift")
        extra = git("rev-parse", "HEAD")
        with self.assertRaises(ValueError):
            gate.evaluate(base, extra, report(base, extra))


if __name__ == "__main__":
    unittest.main()
