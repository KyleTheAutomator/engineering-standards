"""Unsigned payload generation and rejection tests without permissions or network."""

import json
import os
import runpy
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import candidate
from candidate import assemble, bom, rehearse_restore, verify_payloads

ROWS = [
    ["standards@0.1.0", "MIT", "workspace", [], [], ["one@1.0.0:normal"]],
    ["one@1.0.0", "MIT", "hash", [], [], ["two@2.0.0:build"]],
    ["two@2.0.0", "Apache-2.0", "hash", [], [], []],
]


class Candidate(unittest.TestCase):
    def test_rehearsal_requires_clean_source_and_locked_offline_build(self) -> None:
        script = str(Path(candidate.__file__).resolve())
        with TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp):
            original = Path.cwd()
            self.addCleanup(os.chdir, original)
            os.chdir(tmp)
            Path("target").mkdir()
            Path("docs").mkdir()
            Path("docs/dependency-inventory.txt").write_text(
                "\n".join(json.dumps(row) for row in ROWS)
            )
            Path("LICENSE").write_bytes(b"license")
            Path("target/THIRD_PARTY_NOTICES").write_bytes(b"notices")
            with (
                patch("subprocess.check_output", side_effect=["a" * 40, b"modified"]),
                self.assertRaisesRegex(ValueError, "Clean checkout"),
            ):
                candidate.main()
            cargo = Path(tmp) / "cargo"
            cargo.write_text(
                "#!/bin/sh\nset -eu\n"
                'test "$1 $2 $3 $4" = "build --locked --offline --release"\n'
                'mkdir -p "$8/$6/release"\n'
                'cp /usr/bin/true "$8/$6/release/standards"\n'
            )
            cargo.chmod(0o755)
            with (
                patch.dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"]),
                patch("subprocess.check_output", side_effect=["a" * 40, b""]),
            ):
                runpy.run_path(script, run_name="__main__")
            (output,) = Path("target").glob("rehearsal-*/candidate")
            self.assertEqual(
                json.loads((output / "provenance.json").read_bytes())["commit"], "a" * 40
            )

    def test_runtime_dependencies_are_reviewed_and_single_line(self) -> None:
        with TemporaryDirectory() as tmp, patch("subprocess.run") as scan:
            stage = Path(tmp) / "debian/standards"
            stage.mkdir(parents=True)
            expected = "libc6 (>= 2.34), libgcc-s1 (>= 4.2)"
            scan.return_value.stdout = f"shlibs:Depends={expected}\n"
            self.assertEqual(candidate.runtime_dependencies(stage), expected)
            for value in ["", "libc6 (>= ...)", expected + ", other", expected + "\nExtra: field"]:
                scan.return_value.stdout = f"shlibs:Depends={value}\n"
                with self.subTest(value=value), self.assertRaisesRegex(ValueError, "dependencies"):
                    candidate.runtime_dependencies(stage)
            scan.side_effect = subprocess.CalledProcessError(2, ["dpkg-shlibdeps"])
            with self.assertRaises(subprocess.CalledProcessError):
                candidate.runtime_dependencies(stage)

    def test_complete_dependency_graph(self) -> None:
        data = bom(ROWS)
        self.assertEqual(len(data["components"]), 2)
        self.assertEqual(data["dependencies"][1]["dependsOn"], ["two@2.0.0"])
        with self.assertRaises(ValueError):
            bom(ROWS[:-1])
        with self.assertRaises(ValueError):
            bom(ROWS + [ROWS[1]])

    def test_packaging_and_tampering(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "standards"
            shutil.copy("/usr/bin/true", binary)
            binary.chmod(0o755)
            rehearse_restore(binary)
            out = root / "output"
            assemble(out, binary, ROWS, b"notices", "a" * 40)
            verify_payloads(out, binary, ROWS, b"notices", "a" * 40)
            deb = next(out.glob("*.deb"))
            fields = subprocess.run(
                ["dpkg-deb", "--field", deb], capture_output=True, text=True, check=True, timeout=30
            ).stdout
            self.assertIn(
                "Maintainer: KyleTheAutomator <37417054+KyleTheAutomator@users.noreply.github.com>",
                fields,
            )
            self.assertIn("Description: Engineering standards CLI", fields.splitlines())
            self.assertRegex(fields, r"Depends: libc6 \(>= [0-9.]+\)")
            # Minimal Ubuntu images exclude most documentation except copyright.
            installed = root / "installed"
            subprocess.run(
                ["dpkg-deb", "--extract", next(out.glob("*.deb")), installed],
                check=True,
                timeout=60,
            )
            copyright_file = installed / "usr/share/doc/standards/copyright"
            self.assertEqual(
                copyright_file.read_bytes(),
                Path("LICENSE").read_bytes() + b"\nThird-party notices\n\nnotices",
            )
            with self.assertRaises(FileExistsError):
                assemble(out, binary, ROWS, b"notices", "a" * 40)
            for name in (
                "LICENSE",
                "sbom.cdx.json",
                "SHA256SUMS",
                "provenance.json",
                next(out.glob("*.deb")).name,
                next(out.glob("*.tar.gz")).name,
            ):
                item = out / name
                saved = item.read_bytes()
                item.write_bytes(b"invalid")
                with self.assertRaises(ValueError):
                    verify_payloads(out, binary, ROWS, b"notices", "a" * 40)
                item.write_bytes(saved)
            data = json.loads((out / "sbom.cdx.json").read_text())
            self.assertEqual(data["metadata"]["component"]["version"], "0.1.0")


if __name__ == "__main__":
    unittest.main()
