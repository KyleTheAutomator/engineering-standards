"""Reject stale evidence with no network access."""

import io
import json
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review_patch
from eligibility import REPO


class Review(unittest.TestCase):
    def test_cli_checks_api_and_rejects_invalid_numbers(self) -> None:
        with (
            patch.object(sys, "argv", ["review_patch", "0"]),
            patch("subprocess.check_output") as gh,
            self.assertRaisesRegex(SystemExit, "Manual review"),
        ):
            runpy.run_module("review_patch", run_name="__main__")
        gh.assert_not_called()
        with (
            patch("subprocess.check_output", return_value=b"[]"),
            self.assertRaisesRegex(TypeError, "API object"),
        ):
            review_patch.api("pulls/1")
        base, head = "a" * 40, "b" * 40
        pr = {"number": 1, "base": {"sha": base}, "head": {"sha": head}}
        runs = {"workflow_runs": [{"id": 22}]}
        responses = [pr, runs, {}, {"sha": base}, pr, runs]
        with (
            patch.object(sys, "argv", ["review_patch", "1"]),
            patch("eligibility.git", return_value=base),
            patch("eligibility.evaluate", return_value="candidate"),
            patch(
                "subprocess.check_output",
                side_effect=[json.dumps(response).encode() for response in responses],
            ) as gh,
            patch.object(sys, "stdout", io.StringIO()) as output,
        ):
            runpy.run_module("review_patch", run_name="__main__")
            self.assertEqual(output.getvalue().strip(), "candidate")
            self.assertEqual(
                gh.call_args_list[0].args[0],
                ["gh", "api", "--hostname", "github.com", f"repos/{REPO}/pulls/1"],
            )

    def test_invalid_base_and_run_id(self) -> None:
        base, head = "a" * 40, "b" * 40
        pr = {"number": 1, "base": {"sha": base}, "head": {"sha": head}}
        with (
            patch.object(review_patch, "api", return_value=pr),
            patch.object(review_patch, "git", return_value=head),
            self.assertRaisesRegex(ValueError, "trusted base"),
        ):
            review_patch.report(1)
        runs = {"workflow_runs": [{"id": False}]}
        with (
            patch.object(review_patch, "api", side_effect=[pr, runs]),
            patch.object(review_patch, "git", return_value=base),
            self.assertRaisesRegex(ValueError, "Invalid workflow run"),
        ):
            review_patch.report(1)

    def test_recheck(self) -> None:
        base, head = "a" * 40, "b" * 40
        pr = {"number": 1, "base": {"sha": base}, "head": {"sha": head}}
        runs = {"workflow_runs": [{"id": 22}]}
        evidence = [pr, runs, {}, {"sha": base}, pr, runs]
        with (
            patch.object(review_patch, "git", return_value=base),
            patch.object(review_patch, "evaluate", return_value="candidate"),
        ):
            with patch.object(review_patch, "api", side_effect=evidence):
                self.assertEqual(review_patch.report(1), "candidate")
            for index, replacement in [(3, {"sha": head}), (4, {}), (5, {"workflow_runs": []})]:
                changed = list(evidence)
                changed[index] = replacement
                with (
                    patch.object(review_patch, "api", side_effect=changed),
                    self.assertRaises(ValueError),
                ):
                    review_patch.report(1)


if __name__ == "__main__":
    unittest.main()
