"""Exercise the Bash profile with the pinned tools against an isolated Git index."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GENERATOR = Path(__file__).resolve().parents[1] / "scripts" / "profiles.py"
JUST = ("just", "--justfile", "profiles.just")
PROGRAM = '#!/usr/bin/env bash\nprintf "%s\\n" "$1"\n'


class BashProfile(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory(prefix="profile test ")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.env = {
            "HOME": directory.name,
            "PATH": os.environ["PATH"],
            "TMPDIR": directory.name,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }
        self.command("git", "init", "--quiet", "--template=", "--initial-branch=main")
        self.app = self.root / "app"
        (self.app / "tests").mkdir(parents=True)
        (self.app / "docs").mkdir()
        (self.app / "docs/cli.md").write_text("# Print one argument\n", encoding="utf-8")
        (self.app / "echo.sh").write_text(PROGRAM, encoding="utf-8")
        (self.app / "tests/cli.sh").write_text(
            "#!/usr/bin/env bash\n[[ $(bash echo.sh hello) == hello ]]\necho workload-ok\n",
            encoding="utf-8",
        )
        (self.app / "tests/args.bats").write_text(
            """#!/usr/bin/env bats

@test "preserves spaces" {
    run bash echo.sh "two words"
    [[ "$status" -eq 0 && "$output" == "two words" ]]
}
""",
            encoding="utf-8",
        )
        self.command("git", "add", "--", "app")

    def command(self, *args: str, ok: bool = True) -> str:
        result = subprocess.run(
            args,
            check=False,
            cwd=self.root,
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode == 0, ok, output)
        return output

    def profile(self, operation: str, *, ok: bool = True) -> str:
        return self.command(
            sys.executable,
            "-I",
            "-B",
            str(GENERATOR),
            operation,
            "--component",
            "app:bash:cli",
            ok=ok,
        )

    def test_native_bootstrap_verification_and_drift(self) -> None:
        self.profile("init")
        self.profile("check")
        self.command(*JUST, "bootstrap")
        output = self.command(*JUST, "verify")
        self.assertIn("ok 1 preserves spaces", output)
        self.assertIn("workload-ok", output)

        program = self.app / "echo.sh"
        program.write_text(PROGRAM.replace("printf ", "printf   "), encoding="utf-8")
        self.assertIn("echo.sh", self.command(*JUST, "verify", ok=False))
        program.write_text(PROGRAM.replace('"$1"', "$1"), encoding="utf-8")
        self.assertIn("SC2086", self.command(*JUST, "verify", ok=False))
        program.write_text(PROGRAM.replace('"$1"', '"wrong"'), encoding="utf-8")
        self.assertIn("not ok 1 preserves spaces", self.command(*JUST, "verify", ok=False))
        program.write_text(PROGRAM, encoding="utf-8")
        self.command(*JUST, "verify")

        managed = self.root / "profiles.just"
        changed = managed.read_bytes() + b"# locally edited\n"
        managed.write_bytes(changed)
        self.assertIn("drift", self.profile("check", ok=False))
        self.profile("init", ok=False)
        self.assertEqual(managed.read_bytes(), changed)


if __name__ == "__main__":
    unittest.main()
