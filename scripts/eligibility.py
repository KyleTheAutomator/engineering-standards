"""Screen an immutable Cargo patch offline. A positive result grants no merge authority."""

import argparse
import json
import os
import re
import subprocess
import sys
from typing import Any

from dependencies import REGISTRY, SNAPSHOT

REPO = "KyleTheAutomator/engineering-standards"
JOBS = {
    "rust / quality-gate",
    "rust / verify (ubuntu-22.04)",
    "rust / verify (ubuntu-24.04)",
    "rust / verify (ubuntu-26.04)",
}
# Keep all other crates, including native bindings and security dependencies, in manual review.
CANDIDATES = {"itoa", "equivalent"}
SEMVER = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
PACKAGE = re.compile(
    rf'\[\[package\]\]\nname = "([a-zA-Z0-9_-]+)"\nversion = "({SEMVER})"\n'
    rf'source = "{re.escape(REGISTRY)}"\nchecksum = "([a-f0-9]{{64}})"\n'
)


def git(*args: str) -> str:
    """Use committed objects, ignoring replacement refs and inherited hook locations."""
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args],
        timeout=15,
        stderr=subprocess.DEVNULL,
        env={
            "PATH": os.environ["PATH"],
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "",
            "GIT_NO_LAZY_FETCH": "1",
        },
    ).decode("utf-8")


def checks(data: dict[str, Any], base: str, head: str) -> None:
    """Bind the pull request, workflow and every required job to the same candidate."""
    pr, run, jobs = data["pr"], data["run"], data["jobs"]
    if not (
        type(pr["number"]) is int
        and pr["number"] > 0
        and isinstance(pr["labels"], list)
        and pr["state"] == "open"
        and pr["draft"] is False
        and pr["mergeable_state"] == "clean"
        and pr["user"]["login"] == "dependabot[bot]"
        and pr["base"]["ref"] == "main"
        and pr["head"]["ref"].startswith("dependabot/cargo/")
        and pr["base"]["sha"] == base
        and pr["head"]["sha"] == head
        and pr["base"]["repo"]["full_name"] == pr["head"]["repo"]["full_name"] == REPO
        and all(label["name"] in {"dependencies", "rust", "cargo"} for label in pr["labels"])
    ):
        raise ValueError("PR requires manual review")
    links = run["pull_requests"]
    if not (
        type(run["id"]) is int
        and run["id"] > 0
        and isinstance(links, list)
        and run["repository"]["full_name"] == REPO
        and run["head_sha"] == head
        and run["event"] == "pull_request"
        and run["path"] == ".github/workflows/ci.yml"
        and run["status"] == "completed"
        and run["conclusion"] == "success"
        and len(links) == 1
        and links[0]["number"] == pr["number"]
        and links[0]["base"]["sha"] == base
        and links[0]["head"]["sha"] == head
    ):
        raise ValueError("missing current verification")
    if not (
        jobs["total_count"] == len(jobs["jobs"]) == len(JOBS)
        and {job["name"] for job in jobs["jobs"]} == JOBS
        and all(
            job["status"] == "completed"
            and job["conclusion"] == "success"
            and job["head_sha"] == head
            and job["run_id"] == run["id"]
            for job in jobs["jobs"]
        )
    ):
        raise ValueError("incomplete checks")


def patch(old: str, new: str) -> tuple[str, str, str]:
    """Permit only one version and checksum substitution in a canonical Cargo.lock."""
    for package in PACKAGE.finditer(old):
        name, before, digest = package.groups()
        if name not in CANDIDATES or old.count(f'\nname = "{name}"\n') != 1:
            continue
        change = PACKAGE.match(new, package.start())
        if not change or change[1] != name or change[3] == digest:
            continue
        after = change[2]
        major_minor, version = before.rsplit(".", 1)
        prefix, update = after.rsplit(".", 1)
        if (
            prefix == major_minor
            and int(update) > int(version)
            and new == old[: package.start()] + change[0] + old[package.end() :]
        ):
            return name, before, after
    raise ValueError("expected one reviewed patch")


def graph(old: str, new: str, name: str, before: str, after: str) -> None:
    """The trusted base graph can only change IDs and their exact edge references."""
    source, target = f"{name}@{before}", f"{name}@{after}"
    expected = []
    found = 0
    for line in old.splitlines():
        package, license_id, notice, features, hooks, edges = json.loads(line)
        if package == source:
            found += 1
            if (
                hooks
                or edges
                or license_id not in {"MIT", "MIT OR Apache-2.0", "Apache-2.0 OR MIT"}
            ):
                raise ValueError("manual review required")
            if not re.fullmatch("[a-f0-9]{64}", notice):
                raise ValueError("missing notice")
            package = target
        edges = [
            target + edge[len(source) :] if edge.startswith(source + ":") else edge
            for edge in edges
        ]
        row = [package, license_id, notice, features, hooks, edges]
        expected.append(json.dumps(row, separators=(",", ":")) + "\n")
    if found != 1 or "".join(expected) != new:
        raise ValueError("inventory drift")


def evaluate(base: str, head: str, evidence: dict[str, Any]) -> str:
    """Inspect the reviewed Git trees without executing anything in the candidate."""
    if base == head or not all(re.fullmatch("[a-f0-9]{40}", sha) for sha in (base, head)):
        raise ValueError("require exact revisions")
    checks(evidence, base, head)
    git("merge-base", "--is-ancestor", base, head)
    if git("ls-tree", head, "--", ".standards/exceptions.toml"):
        raise ValueError("active exception file")
    changes = git("diff", "--no-ext-diff", "--no-renames", "--raw", "-z", base, head, "--")
    fields = changes.split("\0")
    if (
        len(fields) != 5
        or set(fields[1::2]) != {"Cargo.lock", str(SNAPSHOT)}
        or any(
            not line.startswith(":100644 100644 ") or not line.endswith(" M")
            for line in fields[:-1:2]
        )
    ):
        raise ValueError("unexpected paths or modes")

    def blobs(path: str) -> tuple[str, str]:
        for revision in (base, head):
            if int(git("cat-file", "-s", f"{revision}:{path}")) > 1_048_576:
                raise ValueError("oversized dependency evidence")
        return git("cat-file", "blob", f"{base}:{path}"), git("cat-file", "blob", f"{head}:{path}")

    name, before, after = patch(*blobs("Cargo.lock"))
    graph(*blobs(str(SNAPSHOT)), name, before, after)
    return f"Patch candidate {name} {before} -> {after} at {head}. No approval or merge performed."


def unique_fields(fields: list[tuple[str, Any]]) -> dict[str, Any]:
    if len(dict(fields)) != len(fields):
        raise ValueError("duplicate evidence fields")
    return dict(fields)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("head")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(1_048_577)
        if len(raw) > 1_048_576:
            raise ValueError("oversized evidence")
        print(evaluate(args.base, args.head, json.loads(raw, object_pairs_hook=unique_fields)))
    except (
        ValueError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
        OSError,
        subprocess.SubprocessError,
        RecursionError,
    ):
        sys.exit(
            "DEP-003 manual review required. Check revisions, inventory and verification evidence."
        )
