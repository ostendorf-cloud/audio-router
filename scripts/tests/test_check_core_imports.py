# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of check_core_imports.py on temporary RouterCore trees."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import check_core_imports  # noqa: E402
import fake_tools  # noqa: E402


class Check(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.core = Path(self.temporary.name) / "Sources" / "RouterCore"

    def swift(self, body: str, name: str = "A.swift"):
        path = self.core / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

    def run_check(self):
        return fake_tools.run_script("check_core_imports.py", [str(self.core)])

    def test_allowed_imports_pass(self):
        self.swift("import Foundation\nimport Darwin\n")
        self.assertEqual(self.run_check().code, 0)

    def test_a_forbidden_import_fails_with_file_line_and_module(self):
        self.swift("import Foundation\nimport CoreAudio\n")
        result = self.run_check()
        self.assertEqual(result.code, 1)
        self.assertIn(f"{self.core / 'A.swift'}:2: import CoreAudio", result.stdout)
        self.assertIn("RouterCore may import only Foundation and Darwin", result.stderr)

    def test_testable_and_public_imports_are_read(self):
        self.swift("@testable import SwiftUI\npublic import AppKit\nprivate import Foundation\n")
        result = self.run_check()
        self.assertEqual(result.code, 1)
        self.assertIn(":1: import SwiftUI", result.stdout)
        self.assertIn(":2: import AppKit", result.stdout)
        self.assertNotIn("import Foundation", result.stdout)

    def test_an_allowed_import_with_attribute_and_access_passes(self):
        self.swift("@preconcurrency public import Foundation\n")
        self.assertEqual(self.run_check().code, 0)

    def test_import_struct_takes_the_module_before_the_dot(self):
        self.swift("import struct Foundation.URL\nimport class AppKit.NSView\n")
        result = self.run_check()
        self.assertEqual(result.code, 1)
        self.assertNotIn(":1:", result.stdout)
        self.assertIn(":2: import AppKit", result.stdout)

    def test_a_submodule_of_an_allowed_module_passes(self):
        self.swift("import Darwin.POSIX\n")
        self.assertEqual(self.run_check().code, 0)

    def test_an_import_in_a_comment_is_ignored(self):
        self.swift("// import CoreAudio\nimport Foundation // import AppKit\n")
        self.assertEqual(self.run_check().code, 0)

    def test_two_imports_on_one_line_are_both_read(self):
        self.swift("import Foundation; import CoreAudio; import AppKit\n")
        result = self.run_check()
        self.assertEqual(result.code, 1)
        self.assertIn("import CoreAudio", result.stdout)
        self.assertIn("import AppKit", result.stdout)

    def test_code_that_only_contains_the_word_is_not_an_import(self):
        self.swift("let important = 1\nfunc importer() {}\n")
        self.assertEqual(self.run_check().code, 0)

    def test_a_nested_file_is_read(self):
        self.swift("import Foundation\n")
        self.swift("import CoreAudio\n", "Sub/B.swift")
        result = self.run_check()
        self.assertEqual(result.code, 1)
        self.assertIn("B.swift:1: import CoreAudio", result.stdout)

    def test_an_empty_argument_means_the_default_directory(self):
        root = self.core.parent.parent
        self.swift("import Foundation\n")
        (root / "Other.swift").write_text("import CoreAudio\n", encoding="utf-8")
        result = fake_tools.run_script("check_core_imports.py", [""], cwd=root)
        self.assertEqual(result.code, 0, result.output)

    def test_a_missing_directory_fails(self):
        result = self.run_check()
        self.assertEqual(result.code, 1)
        self.assertIn("is missing", result.stderr)

    def test_an_empty_directory_fails(self):
        self.core.mkdir(parents=True)
        result = self.run_check()
        self.assertEqual(result.code, 1)
        self.assertIn("no Swift file in", result.stderr)

    def test_the_repository_passes(self):
        self.assertEqual(check_core_imports.main([str(ROOT / "Sources" / "RouterCore")]), 0)


if __name__ == "__main__":
    unittest.main()
