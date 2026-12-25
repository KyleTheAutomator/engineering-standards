"""Offline release planning and rejection cases. Never create signing credentials."""

import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from release_check import check_artifacts, check_plan, check_tag

CHANGELOG = """## [Unreleased]

## [1.2.1] - 2026-07-01

### Fixed

- Handle missing configuration.

## [1.2.0] - 2026-05-01
## [1.1.0] - 2026-04-02
"""


def patch() -> dict[str, object]:
    return {"previous": "1.2.0", "class": "patch", "breaking": False,
            "compatibility": "Same command contract."}


class PlanTests(unittest.TestCase):
    def test_compatible_patch_minor_and_initial(self) -> None:
        check_plan(patch(), "1.2.1", CHANGELOG)
        check_plan({**patch(), "class": "minor"}, "1.3.0", CHANGELOG.replace("1.2.1", "1.3.0"))
        initial = CHANGELOG.split("## [1.2.0]")[0].replace("1.2.1", "0.1.0")
        check_plan({**patch(), "previous": "0.0.0", "class": "minor"}, "0.1.0", initial)

    def test_invalid_transitions_and_missing_evidence(self) -> None:
        for data in [
            {"class": "minor"}, {"breaking": True}, {"breaking": "false"},
            {"previous": "0.0.0"}, {"previous": "1.2.2"}, {"compatibility": " "},
            {"approved": True},
        ]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                check_plan({**patch(), **data}, "1.2.1", CHANGELOG)
        for version in ("1.2.2", "1.2", "1.02.1", "v1.2.1", "1.2.1-rc.1"):
            with self.assertRaises(ValueError):
                check_plan(patch(), version, CHANGELOG)

    def test_stable_break_requires_owner_review_migration_and_both_windows(self) -> None:
        major = {**patch(), "class": "major", "breaking": True, "migration": "Switch to new flag.",
                 "deprecated_in": "1.1.0", "approval_reference": "https://github.com/org/repo/issues/1"}
        log = CHANGELOG.replace("1.2.1", "2.0.0")
        check_plan(major, "2.0.0", log)
        for key in ("approval_reference", "migration", "deprecated_in"):
            with self.assertRaises(ValueError):
                check_plan({**major, key: ""}, "2.0.0", log)
        for bad in [log.replace("04-02", "04-03"), log.replace("1.1.0", "1.2.0")]:
            with self.assertRaises(ValueError):
                check_plan(major, "2.0.0", bad)

    def test_first_stable_version_requires_owner_review_reference(self) -> None:
        log = CHANGELOG.replace("1.2.1", "1.0.0").replace("1.2.0", "0.9.0")
        plan = {**patch(), "class": "major", "previous": "0.9.0"}
        with self.assertRaises(ValueError):
            check_plan(plan, "1.0.0", log)
        plan["approval_reference"] = "https://github.com/org/repo/pull/1"
        check_plan(plan, "1.0.0", log)

    def test_pre_stable_break_requires_review_even_on_minor(self) -> None:
        log = CHANGELOG.replace("1.2.1", "0.3.0").replace("1.2.0", "0.2.0")
        plan = {**patch(), "previous": "0.2.0", "class": "minor", "breaking": True,
                "migration": "Update client calls."}
        with self.assertRaises(ValueError):
            check_plan(plan, "0.3.0", log)
        plan["approval_reference"] = "https://github.com/org/repo/issues/1"
        check_plan(plan, "0.3.0", log)


class ArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.commit = "a" * 40
        self.parts = {"fixture@1.0.0"}
        (self.root / "fixture.tar.gz").write_bytes(b"synthetic payload")
        (self.root / "fixture.deb").write_bytes(b"synthetic Debian package")
        (self.root / "LICENSE").write_text("fixture license")
        (self.root / "THIRD_PARTY_NOTICES").write_text("notice")
        (self.root / "sbom.cdx.json").write_text(json.dumps({
            "bomFormat": "CycloneDX", "specVersion": "1.6",
            "components": [{"name": "fixture", "version": "1.0.0", "licenses": [{"expression": "MIT"}]}],
        }))

    def record(self) -> None:
        hashes = {name: hashlib.sha256((self.root / name).read_bytes()).hexdigest()
                  for name in ["fixture.tar.gz", "fixture.deb", "LICENSE", "THIRD_PARTY_NOTICES",
                               "sbom.cdx.json"] if (self.root / name).exists()}
        (self.root / "SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n, h in hashes.items()))
        (self.root / "provenance.json").write_text(json.dumps({"commit": self.commit, "sha256": hashes}))

    def check(self) -> None:
        check_artifacts(self.root, self.commit, self.parts, b"notice")

    def test_rejects_mismatches_extra_files_and_missing_component(self) -> None:
        self.record()
        self.check()
        with self.assertRaises(ValueError):
            check_artifacts(self.root, "b" * 40, self.parts, b"notice")
        with self.assertRaises(ValueError):
            check_artifacts(self.root, self.commit, {"missing@2.0.0"}, b"notice")
        with self.assertRaises(ValueError):
            check_artifacts(self.root, self.commit, self.parts, b"wrong")
        (self.root / "extra").touch()
        with self.assertRaises(ValueError):
            self.check()
        (self.root / "extra").unlink()
        (self.root / "fixture.tar.gz").write_bytes(b"modified")
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_payload_with_recomputed_manifest(self) -> None:
        for name in ("LICENSE", "fixture.deb", "fixture.tar.gz"):
            item = self.root / name
            original = item.read_bytes()
            item.unlink()
            self.record()
            with self.assertRaises(ValueError):
                self.check()
            item.write_bytes(original)

    def test_unsigned_lightweight_and_moved_tags_never_qualify(self) -> None:
        def git(*args: str) -> str:
            return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c",
                                            "user.email=test@example.invalid", *args],
                                           cwd=self.root, text=True, timeout=10).strip()

        git("init", "--template=", "-q")
        git("commit", "--allow-empty", "--no-gpg-sign", "-m", "fixture")
        git("tag", "--no-sign", "v1.0.0")
        git("tag", "-a", "--no-sign", "v1.0.1", "-m", "unsigned")
        for tag in ("v1.0.0", "v1.0.1"):
            with self.assertRaises(ValueError):
                check_tag(self.root, tag, git("rev-parse", tag))
        with self.assertRaises(ValueError):
            check_tag(self.root, "v1.0.1", "0" * 40)


if __name__ == "__main__":
    unittest.main()
