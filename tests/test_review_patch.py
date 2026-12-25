"""Reject stale evidence with no network access."""

import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review_patch


class Review(unittest.TestCase):
    def test_recheck(self) -> None:
        base, head = "a" * 40, "b" * 40
        pr = {"number": 1, "base": {"sha": base}, "head": {"sha": head}}
        runs = {"workflow_runs": [{"id": 22}]}
        evidence = [pr, runs, {}, {"sha": base}, pr, runs]
        with patch.object(review_patch, "git", return_value=base), \
                patch.object(review_patch, "evaluate", return_value="candidate"):
            with patch.object(review_patch, "api", side_effect=evidence):
                self.assertEqual(review_patch.report(1), "candidate")
            for index, replacement in [(3, {"sha": head}), (4, {}), (5, {"workflow_runs": []})]:
                changed = list(evidence)
                changed[index] = replacement
                with patch.object(review_patch, "api", side_effect=changed):
                    with self.assertRaises(ValueError):
                        review_patch.report(1)


if __name__ == "__main__":
    unittest.main()
