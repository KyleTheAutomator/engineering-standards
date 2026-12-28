"""Review the locked Linux dependency graph and assemble its upstream notices."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

TARGET = "x86_64-unknown-linux-gnu"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
SNAPSHOT = Path("docs/dependency-inventory.txt")


def notices(package: dict[str, Any]) -> str:
    """Preserve upstream license texts. Unknown layouts require explicit review."""
    root = Path(package["manifest_path"]).parent
    paths = sorted(
        p
        for p in root.iterdir()
        if p.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "COPYRIGHT", "NOTICE"))
    )
    if not any(p.name.upper().startswith(("LICENSE", "LICENCE", "COPYING")) for p in paths):
        raise ValueError("missing license")
    if "Unicode-3.0" in package["license"] and not (root / "LICENSE-UNICODE").is_file():
        raise ValueError("missing Unicode notice")
    texts = []
    for path in paths:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_048_576:
            raise ValueError("invalid notice")
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            raise ValueError("empty notice")
        texts.append(f"{path.name}\n{text}")
    return "\n".join(texts)


def inventory(data: dict[str, Any]) -> tuple[str, str]:
    """Record graph edges, feature selection and executable build steps without local paths."""
    packages = {p["id"]: p for p in data["packages"]}
    names = {key: f"{p['name']}@{p['version']}" for key, p in packages.items()}
    lines, bundle = [], []
    for node in sorted(data["resolve"]["nodes"], key=lambda n: names[n["id"]]):
        key = node["id"]
        package = packages[key]
        kinds = {kind for target in package["targets"] for kind in target["kind"]}
        hooks = sorted(kinds & {"custom-build", "proc-macro"})
        edges = sorted(
            {
                f"{names[dep['pkg']]}:{info['kind'] or 'normal'}"
                for dep in node["deps"]
                for info in dep["dep_kinds"]
            }
        )
        digest = "workspace"
        if key not in data["workspace_members"]:
            if package["source"] != REGISTRY or not package["license"]:
                raise ValueError("unreviewed dependency source or license")
            text = notices(package)
            digest = hashlib.sha256(text.encode()).hexdigest()
            bundle.append(f"{names[key]} ({package['license']})\n{text}\n")
        fields = [
            names[key],
            package["license"] or "private",
            digest,
            sorted(node["features"]),
            hooks,
            edges,
        ]
        lines.append(json.dumps(fields, separators=(",", ":")))
    if not lines:
        raise ValueError("empty dependency graph")
    return "\n".join(lines) + "\n", "\n".join(bundle)


def main() -> None:
    """Compare by default. Reserve snapshot updates for intentional dependency changes."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh the review snapshot")
    args = parser.parse_args()
    result = subprocess.run(
        [
            "cargo",
            "metadata",
            "--locked",
            "--offline",
            "--format-version",
            "1",
            "--filter-platform",
            TARGET,
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
    snapshot, bundle = inventory(json.loads(result.stdout))
    output = Path("target/THIRD_PARTY_NOTICES")
    for path in (SNAPSHOT, output):
        if path.parent.is_symlink() or path.is_symlink():
            raise ValueError("unsafe path")
        path.parent.mkdir(exist_ok=True)
    if args.write:
        SNAPSHOT.write_text(snapshot, encoding="utf-8")
    if not SNAPSHOT.exists() or SNAPSHOT.read_text(encoding="utf-8") != snapshot:
        sys.exit("Dependency inventory changed. Review the graph and run just review-snapshot.")
    output.write_text(bundle, encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        sys.exit("Cannot verify dependency metadata or notices. Review privately.")
