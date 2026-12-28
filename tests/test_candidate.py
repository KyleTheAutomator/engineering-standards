"""Unsigned payload generation and rejection tests without permissions or network."""

import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from candidate import bom, assemble, rehearse_restore, verify_payloads

ROWS = [
    ["standards@0.1.0", "MIT", "workspace", [], [], ["one@1.0.0:normal"]],
    ["one@1.0.0", "MIT", "hash", [], [], ["two@2.0.0:build"]],
    ["two@2.0.0", "Apache-2.0", "hash", [], [], []],
]


class Candidate(unittest.TestCase):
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
            binary.write_bytes(b"synthetic binary")
            binary.chmod(0o755)
            rehearse_restore(binary)
            out = root / "output"
            assemble(out, binary, ROWS, b"notices", "a" * 40)
            verify_payloads(out, binary, ROWS, b"notices", "a" * 40)
            # Minimal Ubuntu images exclude most documentation except copyright.
            installed = root / "installed"
            subprocess.run(["dpkg-deb", "--extract", next(out.glob("*.deb")), installed],
                           check=True, timeout=60)
            copyright_file = installed / "usr/share/doc/standards/copyright"
            self.assertEqual(copyright_file.read_bytes(),
                             Path("LICENSE").read_bytes() + b"\nThird-party notices\n\nnotices")
            with self.assertRaises(FileExistsError):
                assemble(out, binary, ROWS, b"notices", "a" * 40)
            for name in ("LICENSE", "sbom.cdx.json", "SHA256SUMS", "provenance.json",
                         next(out.glob("*.deb")).name, next(out.glob("*.tar.gz")).name):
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
