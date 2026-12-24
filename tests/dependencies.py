"""Exercise notice generation against synthetic Cargo metadata without network access."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from dependencies import inventory  # noqa: E402


class InventoryTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.package = {
            "name": "fixture",
            "version": "0.1.0",
            "id": "fixture",
            "manifest_path": str(self.root / "Cargo.toml"),
            "license": "MIT",
            "source": "registry+https://github.com/rust-lang/crates.io-index",
            "targets": [],
        }
        self.data = {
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
