# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of the wordmark check."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import check_wordmark  # noqa: E402
import wordmark  # noqa: E402


class DifferingTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        wordmark.write(check_wordmark.NAME, self.root / "copy")

    def test_equal_copies_pass(self) -> None:
        self.assertEqual(check_wordmark.differing(self.root, ("copy",)), [])

    def test_changed_copy_is_reported(self) -> None:
        (self.root / "copy" / "wordmark.svg").write_text("<svg/>", encoding="utf-8")
        problems = check_wordmark.differing(self.root, ("copy",))
        self.assertEqual(len(problems), 1)
        self.assertIn("copy/wordmark.svg differs", problems[0])

    def test_missing_copy_is_reported(self) -> None:
        (self.root / "copy" / "wordmark-dark.svg").unlink()
        problems = check_wordmark.differing(self.root, ("copy",))
        self.assertEqual(problems, ["copy/wordmark-dark.svg is missing"])

    def test_committed_copies_pass(self) -> None:
        self.assertEqual(check_wordmark.differing(ROOT), [])


if __name__ == "__main__":
    unittest.main()
