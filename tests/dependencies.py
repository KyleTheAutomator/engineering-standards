"""Exercise notice generation against synthetic Cargo metadata without network access."""

import json
import os
import runpy
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dependencies
from dependencies import inventory


class InventoryTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.package: dict[str, Any] = {
            "name": "fixture",
            "version": "0.1.0",
            "id": "fixture",
            "manifest_path": str(self.root / "Cargo.toml"),
            "license": "MIT",
            "source": "registry+https://github.com/rust-lang/crates.io-index",
            "targets": [],
        }
        self.data: dict[str, Any] = {
            "packages": [self.package],
            "workspace_members": [],
            "resolve": {"nodes": [{"id": "fixture", "deps": [], "features": []}]},
        }

    def test_detects_graph_hook_license_and_notice_drift(self) -> None:
        notice = self.root / "LICENSE"
        notice.write_text("Synthetic license")
        snapshot, bundle = inventory(self.data)
        self.assertIn("Synthetic license", bundle)
        self.assertNotIn(str(self.root), snapshot)
        self.package["targets"].append({"kind": ["custom-build"]})
        self.assertNotEqual(snapshot, inventory(self.data)[0])
        self.package["targets"].clear()
        self.package["license"] = "Apache-2.0"
        self.assertNotEqual(snapshot, inventory(self.data)[0])
        self.package["license"] = "MIT"
        self.data["resolve"]["nodes"][0]["features"].append("new")
        self.assertNotEqual(snapshot, inventory(self.data)[0])
        self.data["resolve"]["nodes"][0]["features"].clear()
        notice.write_text("Changed notice")
        self.assertNotEqual(snapshot, inventory(self.data)[0])

    def test_rejects_empty_untrusted_and_unlicensed_graphs(self) -> None:
        with self.assertRaisesRegex(ValueError, "empty dependency graph"):
            inventory({"packages": [], "resolve": {"nodes": []}})
        for change in ({"source": "git+file:///unknown"}, {"license": ""}):
            with (
                mock.patch.dict(self.package, change),
                self.assertRaisesRegex(ValueError, "unreviewed"),
            ):
                inventory(self.data)
        self.package["license"] = "Unicode-3.0"
        (self.root / "LICENSE").write_text("fixture")
        with self.assertRaisesRegex(ValueError, "missing Unicode"):
            inventory(self.data)
        (self.root / "LICENSE-UNICODE").write_text("additional notice")
        self.assertIn("additional notice", inventory(self.data)[1])
        self.data["workspace_members"] = ["fixture"]
        self.assertEqual(inventory(self.data)[1], "")

    def test_snapshot_cli_rejects_drift_and_output_links(self) -> None:
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        license_file = self.root / "LICENSE"
        license_file.write_text("fixture notice")

        def cli(*args: str) -> None:
            with (
                mock.patch.object(sys, "argv", ["dependencies", *args]),
                mock.patch(
                    "subprocess.run", return_value=mock.Mock(stdout=json.dumps(self.data))
                ) as cargo,
            ):
                runpy.run_path(dependencies.__file__, run_name="__main__")
                self.assertIn("--offline", cargo.call_args.args[0])
                self.assertIn("--locked", cargo.call_args.args[0])

        with self.assertRaisesRegex(SystemExit, "inventory changed"):
            cli()
        cli("--write")
        cli()
        output = Path("target/THIRD_PARTY_NOTICES")
        self.assertIn("fixture notice", output.read_text())
        license_file.write_text("changed")
        with self.assertRaisesRegex(SystemExit, "inventory changed"):
            cli()
        output.unlink()
        output.symlink_to(license_file)
        with self.assertRaisesRegex(SystemExit, "Cannot verify"):
            cli("--write")
        self.assertEqual(license_file.read_text(), "changed")

    def test_requires_notice_evidence(self) -> None:
        for filename in ("NOTICE", "LICENSE"):
            (self.root / filename).write_text("")
            with self.assertRaises(ValueError):
                inventory(self.data)
        (self.root / "NOTICE").unlink()
        (self.root / "LICENSE").unlink()
        (self.root / "LICENSE").symlink_to("outside")
        with self.assertRaises(ValueError):
            inventory(self.data)


if __name__ == "__main__":
    unittest.main()
