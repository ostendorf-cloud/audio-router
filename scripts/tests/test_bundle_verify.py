# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of bundle_verify.py on a fake app tree in a temporary directory, with fake plutil,
codesign and lipo first on the PATH. Each check has a case that fails with its message. The tree
holds what bundle.py builds; a case damages one part of it."""

import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402

PLIST = {
    "CFBundleIdentifier": "cloud.ostendorf.audio-router",
    "CFBundleExecutable": "audio-router",
    "CFBundleShortVersionString": "1.2.3",
    "CFBundleVersion": "1.2.3",
    "ARFullVersion": "1.2.3-rc.1",
    "LSMinimumSystemVersion": "14.2",
    "LSUIElement": True,
    "NSAudioCaptureUsageDescription": "audio-router captures the audio of the app you choose.",
}
APP = "dist/audio-router.app"
STATES = ("off", "running", "warning", "error")


class Verify(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(
            self.fakes,
            "plutil",
            'log_call()\nsys.exit(int(os.environ.get("FAKE_PLUTIL_STATUS", "0")))\n',
        )
        fake_tools.install(self.fakes, "codesign", fake_tools.CODESIGN_AD_HOC)
        fake_tools.install(
            self.fakes, "lipo", 'log_call()\nprint(os.environ.get("FAKE_ARCHS", "arm64"))\n'
        )
        self.app = self.work / APP
        self.write_app()

    def write_app(self, **overrides):
        plist = {**PLIST, **overrides}
        contents = self.app / "Contents"
        (contents / "MacOS").mkdir(parents=True, exist_ok=True)
        (contents / "Resources").mkdir(parents=True, exist_ok=True)
        (contents / "MacOS" / "audio-router").write_text("binary", encoding="utf-8")
        with (contents / "Info.plist").open("wb") as handle:
            plistlib.dump(plist, handle)
        (contents / "Resources" / "AppIcon.icns").touch()
        for state in STATES:
            (contents / "Resources" / f"menubar-{state}.png").touch()
            (contents / "Resources" / f"menubar-{state}@2x.png").touch()

    def run_script(self, **env):
        return fake_tools.run_script(
            "bundle_verify.py", fake_directory=self.fakes, env=env, cwd=self.work
        )

    def assert_fails(self, message: str, **env):
        result = self.run_script(**env)
        self.assertEqual(result.code, 1, result.output)
        self.assertIn(message, result.stderr)
        return result

    def test_a_good_bundle_passes(self):
        result = self.run_script()
        self.assertEqual(result.code, 0, result.output)
        self.assertIn("archs: arm64", result.stdout)
        self.assertEqual(
            result.calls,
            [
                f"plutil -lint {APP}/Contents/Info.plist",
                f"codesign --verify --deep --strict --verbose=2 {APP}",
                f"codesign -dvv {APP}",
                f"codesign -d --entitlements - --xml {APP}",
                f"lipo -archs {APP}/Contents/MacOS/audio-router",
            ],
        )

    def test_a_failing_plist_lint_stops_first(self):
        result = self.run_script(FAKE_PLUTIL_STATUS="1")
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [f"plutil -lint {APP}/Contents/Info.plist"])

    def test_a_failing_signature_check(self):
        result = self.run_script(FAKE_VERIFY_STATUS="1")
        self.assertEqual(result.code, 1)
        self.assertNotIn("lipo", " ".join(result.calls))

    def test_the_release_level_reaches_the_signature_check(self):
        result = self.run_script(VERIFY_SIGNATURE="developer-id")
        self.assertEqual(result.code, 1)
        self.assertIn("the signature is ad hoc, expected Developer ID", result.stderr)

    def test_ls_ui_element_must_be_true(self):
        self.write_app(LSUIElement=False)
        self.assert_fails("LSUIElement is not true")

    def test_ls_ui_element_given_as_a_string_is_not_true(self):
        self.write_app(LSUIElement="true")
        self.assert_fails("LSUIElement is not true")

    def test_a_missing_ls_ui_element(self):
        plist = {key: value for key, value in PLIST.items() if key != "LSUIElement"}
        with (self.app / "Contents" / "Info.plist").open("wb") as handle:
            plistlib.dump(plist, handle)
        self.assert_fails("LSUIElement is not true")

    def test_the_minimum_system_version_must_be_14_2(self):
        self.write_app(LSMinimumSystemVersion="14.0")
        self.assert_fails("LSMinimumSystemVersion is not 14.2")

    def test_the_usage_description_must_not_be_empty(self):
        self.write_app(NSAudioCaptureUsageDescription="")
        self.assert_fails("NSAudioCaptureUsageDescription is empty")

    def test_the_short_version_must_be_numeric(self):
        self.write_app(CFBundleShortVersionString="1.2.3-rc.1")
        self.assert_fails("CFBundleShortVersionString 1.2.3-rc.1 is not numeric")

    def test_the_bundle_version_must_be_numeric(self):
        self.write_app(CFBundleVersion="1.2.3+5")
        self.assert_fails("CFBundleVersion 1.2.3+5 is not numeric")

    def test_four_part_apple_versions_are_not_numeric(self):
        self.write_app(CFBundleVersion="1.2.3.4")
        self.assert_fails("CFBundleVersion 1.2.3.4 is not numeric")

    def test_the_release_tag_must_match_the_full_version(self):
        self.assertEqual(self.run_script(RELEASE_TAG="v1.2.3-rc.1").code, 0)
        self.assertEqual(self.run_script(RELEASE_TAG="1.2.3-rc.1").code, 0)
        self.assert_fails(
            "ARFullVersion 1.2.3-rc.1 differs from release tag v1.2.3", RELEASE_TAG="v1.2.3"
        )

    def test_an_empty_release_tag_is_ignored(self):
        self.assertEqual(self.run_script(RELEASE_TAG="").code, 0)

    def test_the_icon_is_required(self):
        (self.app / "Contents/Resources/AppIcon.icns").unlink()
        self.assert_fails("AppIcon.icns is missing")

    def test_every_menu_bar_image_is_required(self):
        for state in STATES:
            for name in (f"menubar-{state}.png", f"menubar-{state}@2x.png"):
                with self.subTest(name=name):
                    path = self.app / "Contents/Resources" / name
                    path.unlink()
                    self.assert_fails(f"{name} is missing")
                    path.touch()

    def test_macos_must_hold_only_the_executable(self):
        (self.app / "Contents/MacOS/extra").touch()
        self.assert_fails("Contents/MacOS must hold only audio-router")

    def test_a_nested_file_in_macos_is_not_allowed(self):
        (self.app / "Contents/MacOS/sub").mkdir()
        (self.app / "Contents/MacOS/sub/tool").touch()
        self.assert_fails("Contents/MacOS must hold only audio-router")

    def test_a_missing_executable(self):
        (self.app / "Contents/MacOS/audio-router").unlink()
        self.assert_fails("Contents/MacOS must hold only audio-router")

    def test_the_prototype_is_not_allowed_anywhere_in_the_bundle(self):
        target = self.app / "Contents/Resources/audio-router-proto"
        target.touch()
        result = self.assert_fails("audio-router-proto is in the bundle: ")
        self.assertIn(str(target.relative_to(self.work)), result.stderr)

    def test_a_directory_named_like_the_prototype_is_not_allowed(self):
        (self.app / "Contents/Resources/audio-router-proto.dSYM").mkdir()
        self.assert_fails("audio-router-proto is in the bundle: ")

    def test_only_arm64_is_allowed(self):
        result = self.assert_fails("expected only arm64", FAKE_ARCHS="x86_64 arm64")
        self.assertIn("archs: x86_64 arm64", result.stdout)

    def test_a_missing_app(self):
        for path in sorted(self.app.rglob("*"), reverse=True):
            path.rmdir() if path.is_dir() else path.unlink()
        result = self.run_script()
        self.assertNotEqual(result.code, 0)

    def test_wrong_usage(self):
        result = fake_tools.run_script("bundle_verify.py", ["x"], fake_directory=self.fakes)
        self.assertEqual(result.code, 2)


if __name__ == "__main__":
    unittest.main()
