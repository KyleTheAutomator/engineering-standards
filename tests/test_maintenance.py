"""Exercise the UTC maintenance calendar and bootstrap pin validation offline."""

import unittest
from pathlib import Path
from datetime import date

from maintenance import agenda, assets


class Calendar(unittest.TestCase):
    def test_period_boundaries(self) -> None:
        self.assertEqual(agenda(date(2027, 1, 3)), {})
        self.assertEqual(list(agenda(date(2027, 1, 4))),
                         ["2027-W01", "2027-01", "2027-Q1", "2027"])
        self.assertEqual(list(agenda(date(2027, 1, 11))), ["2027-W02"])
        self.assertEqual(len(agenda(date(2027, 4, 5))), 3)
        self.assertEqual(len(agenda(date(2027, 2, 1))), 2)
        self.assertEqual(list(agenda(date(2024, 12, 30))), ["2025-W01"])

    def test_bootstrap_inventory(self) -> None:
        urls = [url for _, url in assets(Path("bootstrap.sh").read_text())]
        self.assertTrue(all("$" not in url for url in urls))
        self.assertTrue(any(url.endswith("-linux-x64.tar.xz") for url in urls))

    def test_inventory(self) -> None:
        result = assets("fetch tool " + "1" * 64 + " https://example.invalid/tool-v1")
        self.assertEqual(result, [("tool", "https://example.invalid/tool-v1")])
        for invalid in ("", "fetch tool bad https://example.invalid/tool",
                        "download " + "0" * 64 + " http://example.invalid/tool"):
            with self.assertRaises(ValueError):
                assets(invalid)


if __name__ == "__main__":
    unittest.main()
