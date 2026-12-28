"""Exercise additive profile onboarding without user settings, packages or live systems."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import profiles

SCRIPT = Path(profiles.__file__).resolve()


class Profiles(unittest.TestCase):
    def setUp(self) -> None:
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.managed = self.root / "profiles.just"

    def call(self, operation: str, *scopes: str, ok: bool = True) -> str:
        args = [sys.executable, "-I", "-B", str(SCRIPT), operation]
        for scope in scopes:
            args.extend(["--component", scope])
        result = subprocess.run(
            args, check=False, cwd=self.root, capture_output=True, text=True, timeout=10
        )
        self.assertEqual(result.returncode, 0 if ok else 1, result.stderr or result.stdout)
        return result.stdout if ok else result.stderr

    def write(self, name: str, body: str = "fixture\n") -> Path:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        return path

    def test_bootstrap_verify_and_drift(self) -> None:
        cases = [
            ("go", "cli", "go.sum", "go mod verify", "go test -race"),
            ("python", "service", "uv.lock", "uv sync --locked", "mypy --strict"),
            ("typescript", "web", "pnpm-lock.yaml", "pnpm install --frozen-lockfile", "tsc"),
            ("bash", "desktop", "tests/desktop.sh", "shfmt --version", "shellcheck"),
            ("sql", "library", ".sqlfluff", "sqlfluff --version", "sqlfluff lint"),
            (
                "rust",
                "mcp-server",
                "Cargo.lock",
                "cargo fetch --locked",
                "just --justfile Justfile check",
            ),
        ]
        scopes = []
        for language, workload, required, setup, check in cases:
            with self.subTest(language=language):
                scope = f"{language}:{language}:{workload}"
                scopes.append(scope)
                self.write(f"{language}/docs/{workload}.md")
                self.write(f"{language}/tests/{workload}.sh")
                for name in profiles.LANGUAGES[language].files:
                    self.write(f"{language}/{name}")
                if workload in ("mcp-server", "service", "web"):
                    self.write(f"{language}/docs/security/threat-model.md")
                preview = self.call("plan", scope)
                self.assertFalse(self.managed.exists())
                for needle in [setup, check, f"docs/{workload}.md", f"tests/{workload}.sh"]:
                    self.assertIn(needle, preview)
                self.call("init", scope)
                self.assertEqual(preview, self.managed.read_text())
                self.call("check", scope)
                missing = self.root / language / required
                missing.write_text("")
                self.assertIn(required, self.call("check", scope, ok=False))
                missing.write_text("restored")
                self.managed.write_text(preview + "# user customization\n")
                self.assertIn("drift", self.call("check", scope, ok=False))
                self.call("init", scope, ok=False)
                self.assertTrue(self.managed.read_text().endswith("# user customization\n"))
                self.managed.unlink()
        self.call("init", *scopes)
        self.call("check", *reversed(scopes))
        self.call("check", *scopes[1:], ok=False)

    def test_mixed_language_workloads_and_existing_files(self) -> None:
        local = self.write("Justfile", "local:\n    echo local\n")
        scope = ".:go,sql:cli,service"
        self.call("init", scope)
        self.call("init", ".:sql,go:service,cli")
        self.assertEqual(local.read_text(), "local:\n    echo local\n")
        for value in ["go test", "sqlfluff", "tests/sql.sh", "tests/service.sh", "tests/cli.sh"]:
            self.assertIn(value, self.managed.read_text())
        self.assertIn("missing", self.call("check", scope, ok=False))

    def test_unsafe_paths_and_unknown_profiles_stop_before_writes(self) -> None:
        (self.root / "alias").symlink_to(self.root)
        for scope in [
            "../escape:go:cli",
            "alias:go:cli",
            "a;echo:go:cli",
            "/tmp:go:cli",
            ".:java:web",
            ".:go:other",
            ".:go,go:cli",
            ".:go",
            ".:go:cli,cli",
        ]:
            self.call("init", scope, ok=False)
            self.assertFalse(self.managed.exists())
        self.call("init", ".:bash:cli", ".:sql:web", ok=False)
        victim = self.write("victim")
        self.managed.symlink_to(victim)
        self.call("init", ".:go:cli", ok=False)
        self.assertEqual(victim.read_text(), "fixture\n")

    def test_reject_linked_input_and_same_length_recipe_drift(self) -> None:
        scope = ".:bash:cli"
        script = self.write("tests/cli.sh")
        guide = self.write("docs/cli.md")
        self.call("init", scope)
        self.call("check", scope)
        script.unlink()
        script.symlink_to(guide)
        self.assertIn("tests/cli.sh", self.call("check", scope, ok=False))
        original = self.managed.read_bytes()
        changed = original.replace(b"shellcheck", b"unexpected")
        self.assertNotEqual(original, changed)
        self.assertEqual(len(original), len(changed))
        self.managed.write_bytes(changed)
        self.assertIn("drift", self.call("init", scope, ok=False))
        self.assertEqual(self.managed.read_bytes(), changed)

    def test_just_runs_scoped_recipes_and_propagates_failures(self) -> None:
        just = shutil.which("just")
        self.assertIsNotNone(just)
        assert just is not None
        for name in ["go", "python", "typescript", "sql", "bash", "rust"]:
            (self.root / name).mkdir()
            self.write(f"{name}/tests/cli.sh", 'echo "$PWD" >> "$LOG"\n')
        self.write("sql/tests/sql.sh", 'echo migration >> "$LOG"\n')
        names = ["go", "python", "typescript", "sql", "bash", "rust"]
        self.call("init", *(f"{name}:{name}:cli" for name in names))
        tools = self.root / "tools"
        tools.mkdir()
        (tools / "bash").symlink_to("/bin/bash")
        for tool in (
            "cargo",
            "go",
            "gofmt",
            "goimports",
            "golangci-lint",
            "govulncheck",
            "uv",
            "sqlfluff",
            "pnpm",
            "shfmt",
            "shellcheck",
            "bats",
            "standards",
            "just",
            "git",
            "xargs",
        ):
            self.write(
                f"tools/{tool}",
                """#!/bin/bash
echo "$0 $*" >> "$LOG"
[[ "$0" != */"$FAIL" ]]
""",
            ).chmod(0o700)
        log = self.root / "log"
        for task, fail in [("bootstrap", ""), ("verify", ""), ("verify", "go")]:
            result = subprocess.run(
                [just, "--justfile", "profiles.just", task],
                check=False,
                cwd=self.root,
                capture_output=True,
                env={"PATH": str(tools), "LOG": str(log), "FAIL": fail},
                timeout=10,
            )
            self.assertEqual(bool(result.returncode), bool(fail), result.stderr)
        for needle in ["uv sync --locked", "migration", "pnpm audit", "go mod verify", *names]:
            self.assertIn(needle, log.read_text())
        for name in names:
            self.assertIn(str(self.root / name), log.read_text().splitlines())


if __name__ == "__main__":
    unittest.main()
