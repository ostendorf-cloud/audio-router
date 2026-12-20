# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of the file set and of the header text, on small trees in a temporary directory."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import license_files  # noqa: E402

ID = "Apache-2.0"


def make_repository(root: Path, files: dict[str, str]) -> None:
    subprocess.run(["git", "init", "--quiet"], cwd=root, check=True)
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="")


class Styles(unittest.TestCase):
    def test_the_comment_style_of_each_type(self):
        cases = {
            "Sources/RouterCore/A.swift": "//",
            "Package.swift": "//",
            "scripts/render-branding.swift": "//",
            "scripts/example.sh": "#",
            "scripts/check_spelling.py": "#",
            "scripts/tests/test_x.py": "#",
            "hooks/git/commit-msg": "#",
            "apps/landing/shared/settings.ts": "//",
            "apps/landing/eslint.config.mjs": "//",
            "apps/landing/public/theme-preference.js": "//",
        }
        for path, style in cases.items():
            with self.subTest(path=path):
                self.assertEqual(license_files.style_of(path), style)

    def test_types_without_a_header(self):
        for path in (
            "Taskfile.yaml",
            ".github/workflows/check.yaml",
            "Resources/Info.plist.template",
            "Resources/Branding/app-icon.svg",
            "README.md",
            "apps/landing/app/app.vue",
            "apps/landing/app/assets/css/landing.css",
            "apps/landing/node_modules/x/index.js",
            "LICENSE",
            "Resources/AppIcon.iconset/icon_16x16.png",
            "Tests/RouterCoreTests/testdata/case.swift",
            ".build/checkouts/x/Package.swift",
        ):
            with self.subTest(path=path):
                self.assertIsNone(license_files.style_of(path))

    def test_an_exempt_path(self):
        with mock.patch.object(license_files, "EXEMPT_PATHS", ("scripts/vendor.py", "ext")):
            self.assertIsNone(license_files.style_of("scripts/vendor.py"))
            self.assertIsNone(license_files.style_of("ext/a.swift"))
            self.assertEqual(license_files.style_of("extra/a.swift"), "//")


class Headers(unittest.TestCase):
    def test_a_plain_file(self):
        self.assertEqual(
            license_files.with_header("x = 1\n", "#", ID),
            "# Copyright 2026 Simon Ostendorf\n# SPDX-License-Identifier: Apache-2.0\nx = 1\n",
        )

    def test_a_swift_file_gets_a_blank_line(self):
        text = license_files.with_header("import Foundation\n", "//", ID)
        self.assertEqual(
            text,
            "// Copyright 2026 Simon Ostendorf\n"
            "// SPDX-License-Identifier: Apache-2.0\n\nimport Foundation\n",
        )

    def test_the_header_goes_after_a_shebang(self):
        text = license_files.with_header("#!/usr/bin/env bash\nset -e\n", "#", ID)
        self.assertEqual(
            text,
            "#!/usr/bin/env bash\n# Copyright 2026 Simon Ostendorf\n"
            "# SPDX-License-Identifier: Apache-2.0\nset -e\n",
        )

    def test_the_header_goes_after_a_coding_line(self):
        text = license_files.with_header("# -*- coding: utf-8 -*-\nx = 1\n", "#", ID)
        self.assertTrue(text.startswith("# -*- coding: utf-8 -*-\n# Copyright"))

    def test_the_header_goes_after_the_tools_version_of_package_swift(self):
        text = license_files.with_header(
            "// swift-tools-version: 6.0\nimport PackageDescription\n", "//", ID
        )
        self.assertEqual(
            text,
            "// swift-tools-version: 6.0\n// Copyright 2026 Simon Ostendorf\n"
            "// SPDX-License-Identifier: Apache-2.0\n\nimport PackageDescription\n",
        )

    def test_a_missing_copyright_line_goes_above_the_spdx_line(self):
        text = license_files.with_header(
            "#!/usr/bin/env bash\n# SPDX-License-Identifier: Apache-2.0\nset -e\n", "#", ID
        )
        self.assertEqual(
            text,
            "#!/usr/bin/env bash\n# Copyright 2026 Simon Ostendorf\n"
            "# SPDX-License-Identifier: Apache-2.0\nset -e\n",
        )

    def test_windows_line_endings_stay(self):
        text = license_files.with_header("a = 1\r\nb = 2\r\n", "#", ID)
        self.assertEqual(
            text,
            "# Copyright 2026 Simon Ostendorf\r\n# SPDX-License-Identifier: Apache-2.0\r\n"
            "a = 1\r\nb = 2\r\n",
        )

    def test_the_identifier_is_found_in_every_style(self):
        for style in ("#", "//"):
            with self.subTest(style=style):
                text = license_files.with_header("x\n", style, "MIT")
                self.assertEqual(license_files.find_identifier(text), "MIT")

    def test_no_identifier(self):
        self.assertIsNone(license_files.find_identifier("import Foundation\n"))

    def test_an_identifier_below_the_first_lines_does_not_count(self):
        text = "\n" * 5 + "# SPDX-License-Identifier: MIT\n"
        self.assertIsNone(license_files.find_identifier(text))

    def test_the_copyright_line_has_to_sit_above_the_spdx_line(self):
        good = "// Copyright 2026 Simon Ostendorf\n// SPDX-License-Identifier: Apache-2.0\n"
        self.assertTrue(license_files.has_copyright(good, "//"))
        self.assertTrue(license_files.has_copyright("// swift-tools-version: 6.0\n" + good, "//"))
        spdx_only = "// SPDX-License-Identifier: Apache-2.0\n"
        self.assertFalse(license_files.has_copyright(spdx_only, "//"))
        self.assertFalse(license_files.has_copyright(good, "#"))
        other = good.replace("Simon Ostendorf", "Someone Else")
        self.assertFalse(license_files.has_copyright(other, "//"))
        self.assertFalse(license_files.has_copyright(good.replace("2026", "2025"), "//"))


class CoveredFiles(unittest.TestCase):
    def test_the_set(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_repository(
                root,
                {
                    "Package.swift": "// swift-tools-version: 6.0\n",
                    "Sources/A.swift": "import Foundation\n",
                    "Sources/Gen.swift": "// Code generated by x. DO NOT EDIT.\n",
                    "scripts/a.sh": "#!/usr/bin/env bash\n",
                    "empty.py": "",
                    "Taskfile.yaml": "version: '3'\n",
                    "README.md": "# x\n",
                    "Tests/testdata/a.swift": "let a = 1\n",
                    "hooks/git/commit-msg": "#!/usr/bin/env python3\n",
                },
            )
            (root / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
            (root / "ignored.py").write_text("x = 1\n", encoding="utf-8")
            self.assertEqual(
                license_files.covered_files(root),
                ["Package.swift", "Sources/A.swift", "hooks/git/commit-msg", "scripts/a.sh"],
            )

    def test_a_symlink_is_not_listed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_repository(root, {"real.py": "x = 1\n"})
            (root / "link.py").symlink_to("real.py")
            self.assertEqual(license_files.covered_files(root), ["real.py"])


class Identify(unittest.TestCase):
    def test_known_licenses(self):
        apache = "                                 Apache License\n   Version 2.0, January 2004\n"
        self.assertEqual(license_files.identify(apache)[0], "Apache-2.0")
        mit = (
            "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining"
            " a copy\nof this software.\n\nThe above copyright notice and this permission notice"
            " shall be included in all copies.\n"
        )
        self.assertEqual(license_files.identify(mit)[0], "MIT")

    def test_an_unknown_license_is_never_guessed(self):
        self.assertIsNone(license_files.identify("GNU GENERAL PUBLIC LICENSE\nVersion 3\n")[0])
        self.assertIsNone(license_files.identify("")[0])


if __name__ == "__main__":
    unittest.main()
