"""Offline release planning and rejection cases. Never create signing credentials."""

import base64
import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from release_check import check_artifacts, check_plan, check_tag, owner_key
from verify_owner import verify

CHANGELOG = """## [Unreleased]

## [1.2.1] - 2026-07-01

### Fixed

- Handle missing configuration.

## [1.2.0] - 2026-05-01
## [1.1.0] - 2026-04-02
"""


def patch() -> dict[str, object]:
    return {
        "previous": "1.2.0",
        "class": "patch",
        "breaking": False,
        "compatibility": "Same command contract.",
    }


class PlanTests(unittest.TestCase):
    def test_compatible_patch_minor_and_initial(self) -> None:
        check_plan(patch(), "1.2.1", CHANGELOG)
        check_plan({**patch(), "class": "minor"}, "1.3.0", CHANGELOG.replace("1.2.1", "1.3.0"))
        initial = CHANGELOG.split("## [1.2.0]")[0].replace("1.2.1", "0.1.0")
        check_plan({**patch(), "previous": "0.0.0", "class": "minor"}, "0.1.0", initial)

    def test_invalid_transitions_and_missing_evidence(self) -> None:
        invalid: list[dict[str, object]] = [
            {"class": "minor"},
            {"breaking": True},
            {"breaking": "false"},
            {"previous": "0.0.0"},
            {"previous": "1.2.2"},
            {"compatibility": " "},
            {"approved": True},
        ]
        for data in invalid:
            with self.subTest(data=data), self.assertRaises(ValueError):
                check_plan({**patch(), **data}, "1.2.1", CHANGELOG)
        for version in ("1.2.2", "1.2", "1.02.1", "v1.2.1", "1.2.1-rc.1"):
            with self.assertRaises(ValueError):
                check_plan(patch(), version, CHANGELOG)

    def test_stable_break_requires_owner_review_migration_and_both_windows(self) -> None:
        major = {
            **patch(),
            "class": "major",
            "breaking": True,
            "migration": "Switch to new flag.",
            "deprecated_in": "1.1.0",
            "approval_reference": "https://github.com/org/repo/issues/1",
        }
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
        plan = {
            **patch(),
            "previous": "0.2.0",
            "class": "minor",
            "breaking": True,
            "migration": "Update client calls.",
        }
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
        (self.root / "sbom.cdx.json").write_text(
            json.dumps(
                {
                    "bomFormat": "CycloneDX",
                    "specVersion": "1.6",
                    "components": [
                        {"name": "fixture", "version": "1.0.0", "licenses": [{"expression": "MIT"}]}
                    ],
                }
            )
        )

    def record(self) -> None:
        hashes = {
            name: hashlib.sha256((self.root / name).read_bytes()).hexdigest()
            for name in [
                "fixture.tar.gz",
                "fixture.deb",
                "LICENSE",
                "THIRD_PARTY_NOTICES",
                "sbom.cdx.json",
            ]
            if (self.root / name).exists()
        }
        (self.root / "SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n, h in hashes.items()))
        (self.root / "provenance.json").write_text(
            json.dumps({"commit": self.commit, "sha256": hashes})
        )

    def check(self) -> None:
        check_artifacts(self.root, self.commit, self.parts, b"notice")

    def test_release_cli_requires_bound_tag_and_complete_artifacts(self) -> None:
        self.record()
        with tempfile.TemporaryDirectory() as directory:
            original = Path.cwd()
            os.chdir(directory)
            try:
                self.exercise_release_cli()
            finally:
                os.chdir(original)

    def exercise_release_cli(self) -> None:
        Path("CHANGELOG.md").write_text(CHANGELOG)
        Path("plan.json").write_text(json.dumps(patch()))
        Path("target").mkdir()
        Path("target/THIRD_PARTY_NOTICES").write_bytes(b"notice")
        Path("docs").mkdir()
        Path("docs/dependency-inventory.txt").write_text(
            '["fixture@1.0.0","MIT","hash"]\n["standards@1.2.1","MIT","workspace"]\n'
        )
        oid = "b" * 40
        prefix = bytes.fromhex("0000000b") + b"ssh-ed25519" + bytes.fromhex("00000020")
        public = "ssh-ed25519 " + base64.b64encode(prefix + bytes(range(32))).decode()
        annotation = (
            f"object {self.commit}\ntype commit\ntag v1.2.1\n"
            "-----BEGIN SSH SIGNATURE-----\nfixture\n-----END SSH SIGNATURE-----"
        )
        metadata = '{"packages":[{"version":"1.2.1"}]}'

        def cli(*args: str) -> str:
            with (
                mock.patch.object(sys, "argv", ["release_check", "plan.json", *args]),
                mock.patch.object(sys, "stdout", io.StringIO()) as output,
                mock.patch.dict("os.environ", RELEASE_SSH_PUBLIC_KEY=public),
                mock.patch(
                    "subprocess.check_output",
                    side_effect=[metadata, oid, "tag", self.commit, annotation, ""],
                ),
            ):
                runpy.run_module("release_check", run_name="__main__")
                return output.getvalue()

        self.assertIn("Publication disabled", cli())
        with self.assertRaisesRegex(SystemExit, "Release rehearsal failed"):
            cli("--artifacts", str(self.root))
        args = ("--artifacts", str(self.root), "--tag-object", oid)
        self.assertIn("Publication disabled", cli(*args))
        Path("target/THIRD_PARTY_NOTICES").write_bytes(b"wrong")
        with self.assertRaisesRegex(SystemExit, "Release rehearsal failed"):
            cli(*args)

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
            return subprocess.check_output(
                ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
                cwd=self.root,
                text=True,
                timeout=10,
            ).strip()

        git("init", "--template=", "-q")
        git("commit", "--allow-empty", "--no-gpg-sign", "-m", "fixture")
        git("tag", "--no-sign", "v1.0.0")
        git("tag", "-a", "--no-sign", "v1.0.1", "-m", "unsigned")
        for tag in ("v1.0.0", "v1.0.1"):
            with self.assertRaises(ValueError):
                check_tag(self.root, tag, git("rev-parse", tag))
        with self.assertRaises(ValueError):
            check_tag(self.root, "v1.0.1", "0" * 40)


class OwnerTests(unittest.TestCase):
    def test_key_pin_rejects_substitution(self) -> None:
        key = "ssh-ed25519 " + "A" * 68
        for invalid in ("", "ssh-rsa AAA", key + "\n" + key, key + " comment", key):
            with self.assertRaises(ValueError):
                owner_key(invalid)
        prefix = bytes.fromhex("0000000b") + b"ssh-ed25519" + bytes.fromhex("00000020")
        encoded = base64.b64encode(prefix + bytes(range(32))).decode()
        self.assertEqual(owner_key("ssh-ed25519 " + encoded), "ssh-ed25519 " + encoded)

    def test_only_the_pinned_signer_can_pass(self) -> None:
        tag, sha, oid = "v1.2.3", "a" * 40, "b" * 40
        header = f"object {sha}\ntype commit\ntag {tag}\n"
        signature = "-----BEGIN SSH SIGNATURE-----\nfixture\n-----END SSH SIGNATURE-----"
        prefix = bytes.fromhex("0000000b") + b"ssh-ed25519" + bytes.fromhex("00000020")
        public = "ssh-ed25519 " + base64.b64encode(prefix + bytes(range(32))).decode()
        calls = []
        annotation = header + signature
        reject = False

        def execute(argv: list[str], **kwargs: object) -> str:
            self.assertEqual(argv[:2], ["git", "--no-replace-objects"])
            if argv[2] == "rev-parse":
                return sha if argv[3] == "HEAD" else oid
            if argv[2] == "cat-file":
                return "tag" if argv[3] == "-t" else annotation
            self.assertEqual(argv[-2:], ["verify-tag", oid])
            self.assertIn("gpg.ssh.program=/usr/bin/ssh-keygen", argv)
            self.assertIn("gpg.minTrustLevel=fully", argv)
            self.assertTrue(argv[3].startswith("gpg.ssh.allowedSignersFile="))
            allowed = Path(argv[3].split("=", 1)[1])
            self.assertEqual(allowed.read_text(), f'owner namespaces="git" {public}\n')
            calls.append(allowed)
            if reject:
                raise subprocess.CalledProcessError(1, argv)
            return ""

        with (
            mock.patch("subprocess.check_output", side_effect=execute),
            mock.patch.dict("os.environ", RELEASE_SSH_PUBLIC_KEY=public),
        ):
            self.assertEqual(check_tag(Path.cwd(), tag, oid), sha)
            reject = True
            with self.assertRaises(subprocess.CalledProcessError):
                check_tag(Path.cwd(), tag, oid)
            for annotation in (
                header + signature + "\n" + signature,
                header + signature.replace("SSH", "PGP"),
                header.replace(sha, oid) + signature,
            ):
                with self.assertRaises(ValueError):
                    check_tag(Path.cwd(), tag, oid)
            self.assertEqual(len(calls), 2)
            self.assertFalse(any(path.exists() for path in calls))

    def test_owner_cli_checks_remote_and_fails_privately(self) -> None:
        oid, sha = "b" * 40, "a" * 40
        metadata = '{"packages":[{"version":"1.2.3"}]}'
        refs = f"{sha}\trefs/heads/main\n{oid}\trefs/tags/v1.2.3\n"
        args = ["verify_owner", "--tag", "v1.2.3", "--object", oid]
        with (
            mock.patch.object(sys, "argv", args),
            mock.patch("release_check.check_tag", return_value=sha) as tag,
        ):
            with (
                mock.patch("subprocess.check_output", side_effect=[metadata, refs]),
                mock.patch.object(sys, "stdout", io.StringIO()) as output,
            ):
                runpy.run_module("verify_owner", run_name="__main__")
                tag.assert_called_once_with(Path.cwd(), "v1.2.3", oid)
                self.assertIn("Publication remains disabled", output.getvalue())
            with (
                mock.patch("subprocess.check_output", side_effect=OSError("private")),
                self.assertRaisesRegex(SystemExit, "Owner verification failed") as result,
            ):
                runpy.run_module("verify_owner", run_name="__main__")
            self.assertNotIn("private", str(result.exception))

    def test_owner_and_remote_binding(self) -> None:
        sha, oid = "a" * 40, "b" * 40
        metadata = '{"packages":[{"version":"1.2.3"}]}'
        refs = f"{sha}\trefs/heads/main\n{oid}\trefs/tags/v1.2.3\n"
        with mock.patch("verify_owner.check_tag", return_value=sha):
            with mock.patch("subprocess.check_output", side_effect=[metadata, refs]):
                verify("v1.2.3", oid)
            for changed in ("", refs.replace(sha, oid), refs.replace(oid, sha)):
                with (
                    mock.patch("subprocess.check_output", side_effect=[metadata, changed]),
                    self.assertRaises(ValueError),
                ):
                    verify("v1.2.3", oid)
            with (
                mock.patch("subprocess.check_output", return_value=metadata),
                self.assertRaises(ValueError),
            ):
                verify("v1.2.4", oid)


if __name__ == "__main__":
    unittest.main()
