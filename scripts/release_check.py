"""Offline release rehearsal. No tag creation, signing, publication or approval authority."""

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path
from typing import Any

VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
ENTRY = re.compile(rf"^## \[({VERSION})\] - (\d{{4}}-\d{{2}}-\d{{2}})$", re.MULTILINE)


def require(valid: bool, message: str) -> None:
    if not valid:
        raise ValueError(message)


def numbers(version: str) -> tuple[int, ...]:
    require(bool(re.fullmatch(VERSION, version)), "Expected stable numeric SemVer")
    return tuple(map(int, version.split(".")))


def check_plan(plan: dict[str, Any], version: str, changelog: str) -> None:
    """Classify a proposed stable increment and verify the corresponding release notes."""
    allowed = {
        "previous",
        "class",
        "breaking",
        "compatibility",
        "migration",
        "deprecated_in",
        "approval_reference",
    }
    require(set(plan) <= allowed, "Unknown plan field")
    previous = plan["previous"]
    old = numbers(previous)
    major, minor, patch = old
    expected = {
        "major": (major + 1, 0, 0),
        "minor": (major, minor + 1, 0),
        "patch": (major, minor, patch + 1),
    }
    require(numbers(version) == expected[plan["class"]], "Invalid release increment")
    entries = list(ENTRY.finditer(changelog))
    require(bool(entries) and entries[0][1] == version, "Cargo version and notes differ")
    require(
        previous == (entries[1][1] if len(entries) > 1 else "0.0.0"), "Previous release differs"
    )
    end = entries[1].start() if len(entries) > 1 else len(changelog)
    require(bool(changelog[entries[0].end() : end].strip()), "Missing release notes")
    require(bool(plan["compatibility"].strip()), "Missing compatibility review")
    require(isinstance(plan["breaking"], bool), "Missing breaking-change decision")
    if plan["breaking"] or plan["class"] == "major":
        # A reference locates evidence for an independent reviewer. It cannot grant permission.
        require(
            bool(
                re.fullmatch(
                    r"https://github\.com/[^/\s]+/[^/\s]+/(?:issues|pull)/[1-9]\d*(?:#[\w-]+)?",
                    plan.get("approval_reference", ""),
                )
            ),
            "Missing owner review reference",
        )
    if plan["breaking"]:
        require(plan["class"] == ("major" if major else "minor"), "Wrong breaking increment")
        require(bool(plan["migration"].strip()), "Missing migration instructions")
        if major:
            check_deprecation(plan["deprecated_in"], old, entries)


def check_deprecation(start: str, old: tuple[int, ...], entries: list[re.Match[str]]) -> None:
    """Require both the release interval and the elapsed time for stable removals."""
    first = numbers(start)
    require(first[0] == old[0] and first[1] < old[1], "Insufficient deprecation releases")
    dates = [date.fromisoformat(e[2]) for e in entries]
    require(dates == sorted(dates, reverse=True), "Invalid release chronology")
    found = [d for d, e in zip(dates, entries) if e[1] == start]
    require(
        len(found) == 1 and dates[0] - found[0] >= timedelta(days=90),
        "Insufficient deprecation time",
    )


def owner_key(value: str) -> str:
    """Accept only one raw Ed25519 public key. No options, principals or extra lines."""
    require(
        bool(re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]{68}", value)),
        "Missing or malformed owner key",
    )
    blob = base64.b64decode(value.split()[1], validate=True)
    prefix = bytes.fromhex("0000000b") + b"ssh-ed25519" + bytes.fromhex("00000020")
    require(blob.startswith(prefix) and len(blob) == len(prefix) + 32, "Invalid SSH key")
    return value


def check_tag(root: Path, tag: str, expected_oid: str) -> str:
    """Check a previously recorded tag in a trusted checkout. Require a single externally pinned owner key."""

    def git(*args: str) -> str:
        return subprocess.check_output(
            ["git", "--no-replace-objects", *args],
            cwd=root,
            text=True,
            stderr=subprocess.PIPE,
            timeout=20,
        ).strip()

    require(bool(re.fullmatch("v" + VERSION, tag)), "Unexpected tag name")
    require(bool(re.fullmatch("[a-f0-9]{40}", expected_oid)), "Expected full tag object ID")
    ref = f"refs/tags/{tag}"
    require(git("rev-parse", ref) == expected_oid, "Tag object changed")
    require(git("cat-file", "-t", expected_oid) == "tag", "Annotated tag required")
    commit = git("rev-parse", "HEAD")
    annotation = git("cat-file", "tag", expected_oid)
    require(
        annotation.startswith(f"object {commit}\ntype commit\ntag {tag}\n"), "Tag/source mismatch"
    )
    markers = re.findall(r"^-----BEGIN .*?-----$", annotation, re.MULTILINE)
    require(
        markers == ["-----BEGIN SSH SIGNATURE-----"]
        and annotation.endswith("-----END SSH SIGNATURE-----"),
        "Expected one SSH signature",
    )
    key = owner_key(os.environ.get("RELEASE_SSH_PUBLIC_KEY", ""))
    with tempfile.TemporaryDirectory() as tmp:
        allowed = Path(tmp).resolve() / "allowed_signers"
        allowed.write_text(f'owner namespaces="git" {key}\n', encoding="ascii")
        git(
            "-c",
            f"gpg.ssh.allowedSignersFile={allowed}",
            "-c",
            "gpg.ssh.program=/usr/bin/ssh-keygen",
            "-c",
            "gpg.minTrustLevel=fully",
            "verify-tag",
            expected_oid,
        )
    return commit


def check_artifacts(root: Path, commit: str, components: set[str], notices: bytes) -> None:
    """Cross-check a flat candidate directory, checksum manifest and local provenance record."""
    records = {"SHA256SUMS", "provenance.json"}
    names = set()
    require(not root.is_symlink(), "Unexpected directory link")
    for path in root.iterdir():
        require(
            path.is_file() and not path.is_symlink() and path.stat().st_size > 0, "Invalid artifact"
        )
        names.add(path.name)
    hashes = {}
    for line in (root / "SHA256SUMS").read_text().splitlines():
        entry = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9][A-Za-z0-9_.+-]*)", line)
        require(entry is not None, "Malformed checksum entry")
        digest, name = line.split("  ")
        require(name not in hashes and name in names - records, "Unexpected checksum entry")
        actual = hashlib.sha256()
        with (root / name).open("rb") as file:
            for chunk in iter(lambda: file.read(65536), b""):
                actual.update(chunk)
        require(actual.hexdigest() == digest, "Artifact checksum mismatch")
        hashes[name] = digest
    require(set(hashes) == names - records, "Unaccounted candidate file")
    for suffix in (".tar.gz", ".deb"):
        require(sum(name.endswith(suffix) for name in hashes) == 1, "Missing or ambiguous package")
    require("LICENSE" in hashes, "Missing project license")
    provenance = json.loads((root / "provenance.json").read_text())
    require(provenance == {"commit": commit, "sha256": hashes}, "Provenance mismatch")
    require((root / "THIRD_PARTY_NOTICES").read_bytes() == notices, "Notice mismatch")
    sbom = json.loads((root / "sbom.cdx.json").read_text())
    require(
        sbom["bomFormat"] == "CycloneDX" and sbom["specVersion"] == "1.6", "Invalid SBOM header"
    )
    covered = {f"{c['name']}@{c['version']}" for c in sbom["components"] if c.get("licenses")}
    require(
        components == covered and len(sbom["components"]) == len(components),
        "Missing licensed component",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--artifacts", type=Path)
    parser.add_argument("--tag-object")
    args = parser.parse_args()
    metadata = json.loads(
        subprocess.check_output(
            ["cargo", "metadata", "--offline", "--locked", "--format-version", "1", "--no-deps"],
            stderr=subprocess.PIPE,
            timeout=30,
        )
    )
    (package,) = metadata["packages"]
    version = package["version"]
    check_plan(json.loads(args.plan.read_text()), version, Path("CHANGELOG.md").read_text())
    if args.artifacts or args.tag_object:
        require(
            bool(args.artifacts and args.tag_object), "Supply both artifacts and recorded tag ID"
        )
        commit = check_tag(Path.cwd(), "v" + version, args.tag_object)
        rows = Path("docs/dependency-inventory.txt").read_text().splitlines()
        components = {row[0] for row in map(json.loads, rows) if row[2] != "workspace"}
        check_artifacts(
            args.artifacts, commit, components, Path("target/THIRD_PARTY_NOTICES").read_bytes()
        )
    print("Dry run only. Release approval remains independent. Publication disabled.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        sys.exit(
            "Release rehearsal failed. Check the private review evidence. Publication disabled."
        )
