"""Read current GitHub evidence on a trusted checkout. No candidate code or write API."""

import argparse
import json
import re
import subprocess
import sys
from typing import Any

from eligibility import REPO, evaluate, git


def api(path: str) -> dict[str, Any]:
    raw = subprocess.check_output(
        ["gh", "api", "--hostname", "github.com", f"repos/{REPO}/{path}"],
        stderr=subprocess.DEVNULL,
        timeout=30,
    )
    response = json.loads(raw)
    if not isinstance(response, dict):
        raise TypeError("Expected a GitHub API object")
    return response


def report(number: int) -> str:
    if number <= 0:
        raise ValueError("Invalid PR")
    pr = api(f"pulls/{number}")
    base, head = pr["base"]["sha"], pr["head"]["sha"]
    if (
        pr["number"] != number
        or git("rev-parse", "HEAD").strip() != base
        or not re.fullmatch("[0-9a-f]{40}", head)
    ):
        raise ValueError("Review from the current trusted base")
    path = f"actions/workflows/ci.yml/runs?event=pull_request&head_sha={head}&per_page=1"
    (run,) = api(path)["workflow_runs"]
    if type(run["id"]) is not int or run["id"] <= 0:
        raise ValueError("Invalid workflow run")
    jobs = api(f"actions/runs/{run['id']}/jobs?filter=latest&per_page=100")
    verdict = evaluate(base, head, {"pr": pr, "run": run, "jobs": jobs})
    if (
        api("commits/main")["sha"] != base
        or api(f"pulls/{number}") != pr
        or api(path)["workflow_runs"] != [run]
    ):
        raise ValueError("Evidence moved")
    return verdict


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", type=int)
    try:
        print(report(parser.parse_args().number))
    except (OSError, subprocess.SubprocessError, TypeError, ValueError, KeyError, AttributeError):
        sys.exit("Manual review required. Check local commits, PR and latest CI evidence.")
