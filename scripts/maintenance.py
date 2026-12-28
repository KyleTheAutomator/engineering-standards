"""Produce one read-only maintenance checklist per UTC period."""

import re
from datetime import date, datetime, timezone
from pathlib import Path


def agenda(day: date) -> dict[str, str]:
    if day.weekday() != 0:
        return {}
    reviews = {
        day.strftime(
            "%G-W%V"
        ): "Inspect managed file drift, extended tests and dependency proposals."
    }
    if day.day <= 7:
        reviews[day.strftime("%Y-%m")] = (
            "Check compiler support, package compatibility and bootstrap tools against upstream releases."
        )
        if day.month in (1, 4, 7, 10):
            reviews[f"{day.year}-Q{day.month // 3 + 1}"] = (
                "Review exceptions, outstanding mitigations, policy effectiveness and CI retention."
            )
        if day.month == 1:
            reviews[str(day.year)] = "Review every policy rule, profile, release control and owner."
    return reviews


def assets(script: str) -> list[tuple[str, str]]:
    """Report literal HTTPS pins without evaluating any Bash input."""
    rows = []
    node = re.search(r"^node_dir=(node-v[0-9.]+-linux-x64)$", script, re.MULTILINE)
    if node:
        script = script.replace("$node_dir.tar.xz", node[1] + ".tar.xz")
    for line in script.replace("\\\n", " ").splitlines():
        if not line.startswith(("fetch ", "download ")):
            continue
        match = re.fullmatch(
            r'(?:fetch ([\w-]+)|download) [a-f0-9]{64}\s+"?(https://[^"\s]+)"?', line
        )
        if not match or "$" in line:
            raise ValueError("Review unsupported bootstrap download")
        rows.append((match[1] or "archive", match[2]))
    if not rows:
        raise ValueError("Missing download inventory")
    return rows


if __name__ == "__main__":
    today = datetime.now(timezone.utc).date()
    reviews = agenda(today)
    print("## Maintenance review\n")
    for key, text in reviews.items():
        print(f"- [ ] {key} — {text}")
    if not reviews:
        print("Outside the Monday window. Review the most recent scheduled summary.")
    if len(reviews) > 1:
        print("\n### Installed tool sources\n")
        for name, url in assets(Path("bootstrap.sh").read_text()):
            print(f"- {name} `{url}`")
