# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of the version mapping of bundle.py, as functions and through --dry-run: both Apple keys
get the numeric core, ARFullVersion gets the full version, a leading v is dropped and a bad version
is refused. Builds nothing and calls no macOS tool."""

import plistlib
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import bundle  # noqa: E402
import fake_tools  # noqa: E402

NUMERIC = re.compile(r"[0-9]+(\.[0-9]+){0,2}")


class DryRun(unittest.TestCase):
    def check(self, given: str, want_core: str, want_full: str):
        result = fake_tools.run_script("bundle.py", ["--dry-run"], env={"VERSION": given})
        self.assertEqual(result.code, 0, result.stderr)
        plist = plistlib.loads(result.stdout.encode())
        self.assertEqual(plist["CFBundleName"], "Audio Router")
        self.assertEqual(plist["CFBundleDisplayName"], "Audio Router")
        self.assertEqual(plist["CFBundleExecutable"], "audio-router")
        self.assertEqual(plist["CFBundleIdentifier"], "cloud.ostendorf.audio-router")
        self.assertTrue(plist["NSAudioCaptureUsageDescription"].startswith("Audio Router captures"))
        self.assertEqual(plist["CFBundleShortVersionString"], want_core)
        self.assertEqual(plist["CFBundleVersion"], want_core)
        self.assertEqual(plist["ARFullVersion"], want_full)
        self.assertRegex(plist["CFBundleShortVersionString"], NUMERIC)
        self.assertTrue(result.stdout.endswith("</plist>\n"))

    def refuse(self, given: str):
        result = fake_tools.run_script("bundle.py", ["--dry-run"], env={"VERSION": given})
        self.assertEqual(result.code, 1, f"accepted '{given}'")
        self.assertIn("invalid version", result.stderr)

    def test_a_stable_version_stays_as_it_is(self):
        self.check("1.2.3", "1.2.3", "1.2.3")

    def test_a_release_candidate_keeps_its_suffix_only_in_the_full_version(self):
        self.check("0.1.0-rc.2", "0.1.0", "0.1.0-rc.2")

    def test_a_leading_v_is_dropped(self):
        self.check("v0.1.0-rc.2", "0.1.0", "0.1.0-rc.2")

    def test_build_metadata_stays_out_of_the_apple_keys(self):
        self.check("1.2.3+build.5", "1.2.3", "1.2.3+build.5")

    def test_a_version_without_a_patch_part_is_refused(self):
        self.refuse("1.2")

    def test_a_version_with_a_leading_zero_is_refused(self):
        self.refuse("01.2.3")

    def test_a_version_with_a_double_dash_is_refused(self):
        self.refuse("1.2.3-rc--1")

    def test_a_version_over_64_characters_is_refused(self):
        self.refuse("1.2.3-" + "a" * 60)

    def test_a_version_of_64_characters_is_accepted(self):
        full = "1.2.3-" + "a" * 58
        self.assertEqual(len(full), 64)
        self.check(full, "1.2.3", full)

    def test_wrong_usage(self):
        self.assertEqual(fake_tools.run_script("bundle.py", ["--build"]).code, 2)
        self.assertEqual(fake_tools.run_script("bundle.py", ["--dry-run", "x"]).code, 2)


class Mapping(unittest.TestCase):
    def test_choose_version_takes_the_given_version_without_a_v(self):
        self.assertEqual(bundle.choose_version("v1.2.3", "ignored"), "1.2.3")
        self.assertEqual(bundle.choose_version("1.2.3", ""), "1.2.3")

    def test_choose_version_uses_a_described_version(self):
        self.assertEqual(bundle.choose_version("", "v0.1.0"), "0.1.0")
        self.assertEqual(bundle.choose_version("", "0.1.0-rc.1"), "0.1.0-rc.1")

    def test_choose_version_marks_a_commit_hash(self):
        self.assertEqual(bundle.choose_version("", "ad4c3f4"), "0.0.0-dev-ad4c3f4")
        self.assertEqual(bundle.choose_version("", "v0.1.0-3-gad4c3f4"), "0.1.0-3-gad4c3f4")
        self.assertEqual(bundle.choose_version("", "nightly"), "0.0.0-dev-nightly")

    def test_choose_version_falls_back_without_git_output(self):
        self.assertEqual(bundle.choose_version("", ""), "0.0.0-dev")

    def test_the_marked_hash_is_a_valid_version(self):
        bundle.check_version(bundle.choose_version("", "ad4c3f4"))

    def test_check_version(self):
        for good in ("0.0.0", "1.2.3", "10.20.30-rc.1", "1.2.3+b.5", "0.0.0-dev"):
            with self.subTest(good=good):
                bundle.check_version(good)
        for bad in ("", "1.2", "01.2.3", "1.2.3-", "1.2.3--x", "v1.2.3", "1.2.3-rc 1", "a" * 65):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bundle.check_version(bad)

    def test_numeric_core(self):
        self.assertEqual(bundle.numeric_core("1.2.3"), "1.2.3")
        self.assertEqual(bundle.numeric_core("1.2.3-rc.1"), "1.2.3")
        self.assertEqual(bundle.numeric_core("1.2.3+5"), "1.2.3")

    def test_render_plist_replaces_every_placeholder(self):
        template = "<a>@VERSION@</a><b>@VERSION@</b><c>@FULL_VERSION@</c>\n\n"
        self.assertEqual(
            bundle.render_plist(template, "1.2.3-rc.1"),
            "<a>1.2.3</a><b>1.2.3</b><c>1.2.3-rc.1</c>\n",
        )


if __name__ == "__main__":
    unittest.main()
