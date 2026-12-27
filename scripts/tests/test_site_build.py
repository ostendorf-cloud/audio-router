# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of site_build.py and of the pure parts of image_check.py."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import image_check  # noqa: E402
import site_build  # noqa: E402


class SiteBuild(unittest.TestCase):
    def test_every_site_has_a_build_environment_with_placeholders(self) -> None:
        for name in site_build.SITES:
            text = (ROOT / "build" / name / "build.env").read_text(encoding="utf-8")
            values = site_build.parse_environment(text)
            self.assertEqual(values["NUXT_APP_BASE_URL"], "/__ss_base__/", name)
            self.assertIn("__ss_origin__", text, name)

    def test_the_environment_skips_comments_and_blank_lines(self) -> None:
        self.assertEqual(
            site_build.parse_environment("# a=b\n\nA=1\nB = 2\n"), {"A": "1", "B": "2"}
        )

    def test_missing_files_and_source_maps_are_found(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            public = Path(tmp)
            (public / "app.js.map").write_text("{}")
            for name in site_build.SITES:
                self.assertEqual(
                    site_build.missing_files(name, public), list(site_build.EXPECTED[name])
                )
            self.assertEqual(site_build.source_maps(public), ["app.js.map"])

    def test_the_command_builds_the_named_site(self) -> None:
        self.assertIn("@audio-router/docs", site_build.build_command("docs"))


class ImageCheck(unittest.TestCase):
    def test_every_image_has_a_page_an_environment_and_a_containerfile(self) -> None:
        for name in image_check.SITE_IMAGES:
            self.assertIn(name, image_check.PAGES)
            self.assertIn(name, image_check.PREFIXES)
            self.assertIn("STATIC_SERVER_PUBLIC_URL", image_check.EXAMPLE_ENV[name])
            self.assertTrue((ROOT / "build" / name / "Containerfile").is_file())

    def test_the_images_hold_no_operator_data(self) -> None:
        for name in image_check.SITE_IMAGES:
            text = (ROOT / "build" / name / "Containerfile").read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?m)^ENV .*STATIC_SERVER_VAR_OPERATOR")

    def test_the_landing_page_links_the_docs_and_names_the_operator(self) -> None:
        start = '<a href="https://docs.example.com">'
        self.assertEqual(image_check.landing_findings(start, image_check.OPERATOR), [])
        self.assertEqual(len(image_check.landing_findings("", "")), 2)


if __name__ == "__main__":
    unittest.main()
