# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of lint_swiftui_macros.py on temporary Sources trees."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402

HEADER = "// Copyright 2026 Simon Ostendorf\n// SPDX-License-Identifier: Apache-2.0\n"

CLEAN = """\
import SwiftUI
import Observation

/// A comment may name @State, the check drops it.
struct Row: View {
    @Bindable var model: Model
    @Environment(\\.dismiss) private var dismiss
    @StateObject var legacy = Legacy()
    var stateText = "State"
    var body: some View { Text("x") } // @State in a trailing comment
}"""

# The Foundation types share names with the macros. Only the # spelling is a macro.
WORDS = """\
import Foundation

#if DEBUG
let predicate: Predicate<Int>? = nil
let expression: Expression<Int, Bool>? = nil
#endif
let bundle = Bundle.main
let state: SwiftUI.State<Int>? = nil
func entry(_ animatable: Bool, previewable: Bool) {}
let mail = "user@Statehouse.example\""""


class Lint(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)

    def write(self, tree: str, name: str, body: str):
        path = self.work / tree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{HEADER}\n{body}\n", encoding="utf-8")

    def expect(self, tree: str, code: int, text: str = ""):
        result = fake_tools.run_script("lint_swiftui_macros.py", [str(self.work / tree)])
        self.assertEqual(result.code, code, result.output)
        self.assertIn(text, result.output)
        return result

    def test_a_clean_tree_passes(self):
        self.write("clean", "View.swift", CLEAN)
        self.expect("clean", 0)

    def test_types_and_words_named_like_the_macros_pass(self):
        self.write("words", "Words.swift", WORDS)
        self.expect("words", 0)

    def test_state_fails_with_file_line_and_reason(self):
        body = (
            "import SwiftUI\n\nstruct List: View {\n    @State private var pending: Int?\n"
            '    var body: some View { Text("x") }\n}'
        )
        self.write("state", "App/List.swift", body)
        self.expect(
            "state",
            1,
            "App/List.swift:7: @State is a macro of the SwiftUIMacros plugin, "
            "which ships with Xcode only.",
        )

    def test_each_macro_fails(self):
        cases = {
            "@SwiftUI.State": ("struct Q { @SwiftUI.State var value = 0 }", "Q.swift:4: @State"),
            "@Entry": (
                "extension EnvironmentValues { @Entry var level: Int = 0 }",
                "E.swift:4: @Entry",
            ),
            "#Preview": (
                '#Preview { Text("x") }',
                "P.swift:4: #Preview is a macro of the PreviewsMacros plugin",
            ),
            "@Animatable": (
                "@Animatable struct Shape {}",
                "A.swift:4: @Animatable is a macro of the SwiftUIMacros plugin",
            ),
            "@AnimatableIgnored": (
                "struct Shape { @AnimatableIgnored var id = 0 }",
                "I.swift:4: @AnimatableIgnored is a macro",
            ),
            "@Previewable": (
                "    @Previewable var on = false",
                "V.swift:4: @Previewable is a macro of the PreviewsMacros plugin",
            ),
            "#Predicate": (
                "let adults = #Predicate<Int> { age in age >= 18 }",
                "R.swift:4: #Predicate is a macro of the FoundationMacros plugin",
            ),
            "#Expression": (
                "let double = #Expression<Int, Int> { value in value * 2 }",
                "X.swift:4: #Expression is a macro of the FoundationMacros plugin",
            ),
            "#bundle": (
                "let resources = #bundle",
                "B.swift:4: #bundle is a macro of the FoundationMacros plugin",
            ),
            "#Foundation.Predicate": (
                "let any = #Foundation.Predicate<Int> { _ in true }",
                "F.swift:4: #Predicate",
            ),
        }
        for index, (name, (body, want)) in enumerate(cases.items()):
            with self.subTest(name=name):
                tree = f"tree-{index}"
                self.write(tree, want.split(":", 1)[0], body)
                self.expect(tree, 1, want)

    def test_one_bad_file_in_a_clean_tree_fails(self):
        self.write("mixed", "Clean.swift", "struct Clean {}")
        self.write("mixed", "Bad.swift", "struct Bad { @Previewable @State var on = false }")
        self.expect("mixed", 1, "Bad.swift:4: @Previewable")

    def test_the_final_message_names_the_directory(self):
        self.write("final", "Bad.swift", "@State var x = 0")
        result = self.expect("final", 1)
        self.assertIn("are not allowed in", result.stderr)
        self.assertIn("See AGENTS.md.", result.stderr)

    def test_an_empty_argument_means_the_default_directory(self):
        # Sources of the repository is the default. An empty argument must not scan ".".
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "Sources").mkdir()
            (Path(directory) / "Sources" / "A.swift").write_text("struct A {}\n", encoding="utf-8")
            (Path(directory) / "Other.swift").write_text("@State var x = 0\n", encoding="utf-8")
            result = fake_tools.run_script("lint_swiftui_macros.py", [""], cwd=Path(directory))
            self.assertEqual(result.code, 0, result.output)

    def test_a_missing_directory_is_an_error(self):
        self.expect("does-not-exist", 2, "is not a directory")

    def test_a_tree_without_swift_files_is_an_error(self):
        (self.work / "empty").mkdir()
        self.expect("empty", 2, "no Swift file")


if __name__ == "__main__":
    unittest.main()
