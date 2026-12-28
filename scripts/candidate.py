"""Package a local Linux rehearsal. Never sign, upload, install system-wide or publish."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from typing import Any

from release_check import check_artifacts, numbers, require

Rows = list[list[Any]]
MAINTAINER = "KyleTheAutomator <37417054+KyleTheAutomator@users.noreply.github.com>"


def bom(rows: Rows) -> dict[str, Any]:
    """Use the reviewed Cargo inventory, including build and transitive dependencies."""
    ids = {row[0] for row in rows}
    require(len(ids) == len(rows), "Duplicate component")
    (root,) = [row for row in rows if row[2] == "workspace"]
    name, version = root[0].split("@")
    require(name == "standards", "Unexpected package")
    numbers(version)
    components, edges = [], []
    for key, license_text, digest, _, _, links in rows:
        name, version = key.split("@")
        deps = sorted({link.rsplit(":", 1)[0] for link in links})
        require(set(deps) <= ids, "Missing dependency")
        edges.append({"ref": key, "dependsOn": deps})
        if digest != "workspace":
            components.append(
                {
                    "type": "library",
                    "bom-ref": key,
                    "name": name,
                    "version": version,
                    "licenses": [{"expression": license_text}],
                }
            )
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "metadata": {
            "component": {
                "type": "application",
                "bom-ref": root[0],
                "name": "standards",
                "version": root[0].split("@")[1],
            }
        },
        "components": components,
        "dependencies": edges,
    }


def debian_copyright(license_text: bytes, notices: bytes) -> bytes:
    """Keep all terms in the file retained by minimal Ubuntu installations."""
    return license_text + b"\nThird-party notices\n\n" + notices


def runtime_dependencies(stage: Path) -> str:
    """Read installed package symbol metadata without executing the candidate."""
    (stage.parent / "control").write_text(
        "Source: standards\n\nPackage: standards\nArchitecture: amd64\n"
    )
    result = subprocess.run(
        ["dpkg-shlibdeps", "-O", "-edebian/standards/usr/bin/standards"],
        cwd=stage.parent.parent,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        timeout=60,
    )
    # Require a versioned libc and reject new libraries until reviewed.
    match = re.fullmatch(
        r"shlibs:Depends=(libc6 \(>= [0-9]+(?:\.[0-9]+)+\)(?:, libgcc-s1 \(>= [0-9]+(?:\.[0-9]+)+\))?)\n?",
        result.stdout,
    )
    if not match:
        raise ValueError("Review unexpected Debian runtime dependencies")
    return match[1]


def package(out: Path, binary: Path, version: str) -> None:
    """Stage a script-free Debian package, with license files alongside the binary."""
    with TemporaryDirectory() as tmp:
        stage = Path(tmp) / "debian/standards"
        (stage / "DEBIAN").mkdir(parents=True)
        (stage / "usr/bin").mkdir(parents=True)
        shutil.copy(binary, stage / "usr/bin/standards")
        depends = runtime_dependencies(stage)
        (stage / "DEBIAN/control").write_text(
            f"Package: standards\nVersion: {version}\nArchitecture: amd64\n"
            f"Maintainer: {MAINTAINER}\nDepends: {depends}\n"
            "Description: Engineering standards CLI (local rehearsal)\n"
        )
        docs = stage / "usr/share/doc/standards"
        docs.mkdir(parents=True)
        (docs / "copyright").write_bytes(
            debian_copyright(
                (out / "LICENSE").read_bytes(), (out / "THIRD_PARTY_NOTICES").read_bytes()
            )
        )
        shutil.copy(out / "THIRD_PARTY_NOTICES", docs)
        stage.chmod(0o755)
        for item in stage.rglob("*"):
            item.chmod(0o755 if item.is_dir() or item == stage / "usr/bin/standards" else 0o644)
        deb = out / f"standards_{version}_amd64.deb"
        subprocess.run(
            [
                "dpkg-deb",
                "--root-owner-group",
                "--build",
                stage,
                deb,
            ],
            check=True,
            timeout=90,
        )
        metadata = subprocess.run(
            ["dpkg-deb", "--field", deb], text=True, stdout=subprocess.PIPE, check=True, timeout=30
        ).stdout.splitlines()
        require(f"Depends: {depends}" in metadata, "Wrong Debian dependencies")
        require(f"Maintainer: {MAINTAINER}" in metadata, "Wrong Debian maintainer")


def normalized(member: tarfile.TarInfo) -> tarfile.TarInfo:
    require(member.isfile(), "Unexpected archive member")
    member.uid = member.gid = 0
    member.uname = member.gname = "root"
    member.mode = 0o755 if member.name == "standards" else 0o644
    return member


def assemble(out: Path, binary: Path, rows: Rows, notices: bytes, commit: str) -> None:
    sbom = bom(rows)
    version = sbom["metadata"]["component"]["version"]
    out.mkdir()
    shutil.copy("LICENSE", out)
    (out / "THIRD_PARTY_NOTICES").write_bytes(notices)
    (out / "sbom.cdx.json").write_text(json.dumps(sbom, indent=2) + "\n")
    with tarfile.open(out / f"standards-{version}-linux-amd64.tar.gz", "w:gz") as archive:
        archive.add(binary, arcname="standards", filter=normalized)
        for name in ("LICENSE", "THIRD_PARTY_NOTICES"):
            archive.add(out / name, arcname=name, filter=normalized)
    package(out, binary, version)
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir())}
    (out / "SHA256SUMS").write_text("".join(f"{h}  {n}\n" for n, h in hashes.items()))
    (out / "provenance.json").write_text(json.dumps({"commit": commit, "sha256": hashes}) + "\n")


def verify_payloads(out: Path, binary: Path, rows: Rows, notices: bytes, commit: str) -> None:
    """Inspect the packages this process just built, without executing packaged scripts."""
    check_artifacts(out, commit, {r[0] for r in rows if r[2] != "workspace"}, notices)
    sbom = bom(rows)
    require(json.loads((out / "sbom.cdx.json").read_text()) == sbom, "SBOM mismatch")
    require((out / "LICENSE").read_bytes() == Path("LICENSE").read_bytes(), "License mismatch")
    version = sbom["metadata"]["component"]["version"]
    files = {
        "standards": binary,
        "LICENSE": out / "LICENSE",
        "THIRD_PARTY_NOTICES": out / "THIRD_PARTY_NOTICES",
    }
    with tarfile.open(out / f"standards-{version}-linux-amd64.tar.gz") as archive:
        require(archive.getnames() == list(files), "Unexpected archive entries")
        for name, path in files.items():
            member = archive.getmember(name)
            mode = 0o755 if name == "standards" else 0o644
            require(
                member.isfile() and member.mode == mode and member.uid == member.gid == 0,
                "Invalid archive permissions",
            )
            payload = archive.extractfile(member)
            require(
                payload is not None and payload.read() == path.read_bytes(), "Wrong archive bytes"
            )
    with TemporaryDirectory() as tmp:
        deb = out / f"standards_{version}_amd64.deb"
        subprocess.run(["dpkg-deb", "--extract", deb, tmp], check=True, timeout=60)
        root = Path(tmp)
        paths = [
            root / "usr/bin/standards",
            root / "usr/share/doc/standards/copyright",
            root / "usr/share/doc/standards/THIRD_PARTY_NOTICES",
        ]
        expected = [
            binary.read_bytes(),
            debian_copyright(Path("LICENSE").read_bytes(), notices),
            notices,
        ]
        for installed, content in zip(paths, expected, strict=True):
            require(
                not installed.is_symlink() and installed.read_bytes() == content,
                "Unexpected Debian payload",
            )
        require(os.access(paths[0], os.X_OK), "Binary lost execute permission")


def rehearse_restore(binary: Path) -> None:
    """Simulate replacement and recovery in a disposable user install, never on the host."""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        previous = root / "previous"
        installed = root / "standards"
        data = root / "project"
        data.write_bytes(b"project state")
        installed.write_bytes(b"previous fixture")
        shutil.copy(installed, previous)
        shutil.copy(binary, installed)
        require(installed.read_bytes() == binary.read_bytes(), "Copy failed")
        previous.replace(installed)
        require(installed.read_bytes() == b"previous fixture", "Restore failed")
        installed.unlink()
        require(data.read_bytes() == b"project state", "Unexpected data change")


def main() -> None:
    require(
        os.uname().sysname == "Linux" and os.uname().machine == "x86_64",
        "Only native Linux amd64 is supported",
    )
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    require(
        not subprocess.check_output(["git", "status", "--porcelain"]), "Clean checkout required"
    )
    target = "x86_64-unknown-linux-gnu"
    build = Path(mkdtemp(prefix="rehearsal-", dir="target"))
    with TemporaryDirectory(dir=build) as cache:
        subprocess.run(
            [
                "cargo",
                "build",
                "--locked",
                "--offline",
                "--release",
                "--target",
                target,
                "--target-dir",
                cache,
            ],
            check=True,
            timeout=600,
        )
        binary = build / "standards"
        shutil.copy(Path(cache) / target / "release/standards", binary)
    rows = [
        json.loads(line) for line in Path("docs/dependency-inventory.txt").read_text().splitlines()
    ]
    notices = Path("target/THIRD_PARTY_NOTICES").read_bytes()
    out = build / "candidate"
    assemble(out, binary, rows, notices, commit)
    verify_payloads(out, binary, rows, notices, commit)
    rehearse_restore(binary)
    print(f"Unsigned rehearsal only. Review {out}")


if __name__ == "__main__":
    main()
