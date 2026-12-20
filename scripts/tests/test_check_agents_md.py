# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of the line limit of AGENTS.md files."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import check_agents_md  # noqa: E402
from test_license_files import make_repository  # noqa: E402


def run(root: Path, *argv: str) -> tuple[int, str]:
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        code = check_agents_md.main(list(argv), root=root)
    return code, err.getvalue()


class Limit(unittest.TestCase):
    def test_a_file_within_the_limit_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_repository(root, {"AGENTS.md": "x\n" * check_agents_md.LIMIT})
            self.assertEqual(run(root)[0], 0)

    def test_a_file_over_the_limit_fails_and_is_named(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            long = "x\n" * (check_agents_md.LIMIT + 1)
            make_repository(root, {"AGENTS.md": "x\n", "a/AGENTS.md": long, "README.md": long})
            code, err = run(root)
            self.assertEqual(code, 1)
            self.assertIn("a/AGENTS.md: 121 lines", err)
            self.assertNotIn("README.md", err)

    def test_no_file_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_repository(root, {"README.md": "x\n"})
            self.assertEqual(run(root)[0], 1)

    def test_wrong_arguments(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(run(Path(directory), "--all")[0], 2)


if __name__ == "__main__":
    unittest.main()
