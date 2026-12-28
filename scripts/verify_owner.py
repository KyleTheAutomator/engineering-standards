"""Read-only verification from the reviewed main checkout. Never run tag-provided code."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from release_check import check_tag, require

REMOTE = "https://github.com/KyleTheAutomator/engineering-standards.git"


def verify(tag: str, oid: str) -> None:
    commit = check_tag(Path.cwd(), tag, oid)
    metadata = json.loads(
        subprocess.check_output(
            ["cargo", "metadata", "--offline", "--no-deps", "--locked", "--format-version", "1"],
            timeout=60,
            stderr=subprocess.PIPE,
        )
    )
    (package,) = metadata["packages"]
    require(tag == "v" + package["version"], "Wrong package version")
    ref = "refs/tags/" + tag
    refs = subprocess.check_output(
        ["git", "ls-remote", "--refs", REMOTE, "refs/heads/main", ref],
        text=True,
        timeout=30,
        stderr=subprocess.PIPE,
    ).splitlines()
    require(
        sorted(refs) == sorted([f"{commit}\trefs/heads/main", f"{oid}\t{ref}"]),
        "Remote tag or main changed",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--object", required=True)
    args = parser.parse_args()
    try:
        verify(args.tag, args.object)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        sys.exit("Owner verification failed. Check the signer pin, version and remote refs.")
    print("Tag matches the pinned owner and current main. Publication remains disabled.")
