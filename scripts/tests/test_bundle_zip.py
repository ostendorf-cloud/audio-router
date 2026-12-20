# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of bundle_zip.py on a fake app tree in a temporary directory, with a fake ditto that
writes and reads real zip files, and a fake codesign. The real ditto is never involved: that it
keeps the seal is what the bundle CI job proves."""

import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402

# `ditto -c -k ... <app> <zip>` writes the entries of FAKE_ZIP_ENTRIES (one per line, a trailing
# slash makes a directory) and fails with 9 when the zip exists already. `ditto -x -k <zip> <dir>`
# unzips. FAKE_DITTO_FAIL names the mode that fails: create or extract.
FAKE_DITTO = """\
import zipfile

log_call()
mode = ARGS[0]
if mode == "-c":
    if os.environ.get("FAKE_DITTO_FAIL") == "create":
        sys.exit(5)
    target = ARGS[-1]
    if os.path.exists(target):
        print("ditto: the zip exists already", file=sys.stderr)
        sys.exit(9)
    default = "audio-router.app/\\naudio-router.app/Contents/x"
    entries = os.environ.get("FAKE_ZIP_ENTRIES", default).split("\\n")
    with zipfile.ZipFile(target, "w") as archive:
        for entry in entries:
            archive.writestr(entry, "" if entry.endswith("/") else "data")
elif mode == "-x":
    if os.environ.get("FAKE_DITTO_FAIL") == "extract":
        sys.exit(6)
    with zipfile.ZipFile(ARGS[2]) as archive:
        archive.extractall(ARGS[3])
else:
    sys.exit(64)
"""


class Zip(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "ditto", FAKE_DITTO)
        fake_tools.install(self.fakes, "codesign", fake_tools.CODESIGN_AD_HOC)
        self.scratch = self.work / "tmp"
        self.scratch.mkdir()
        self.write_app("1.2.3-rc.1")

    def write_app(self, version: str):
        contents = self.work / "dist/audio-router.app/Contents"
        contents.mkdir(parents=True, exist_ok=True)
        with (contents / "Info.plist").open("wb") as handle:
            plistlib.dump({"ARFullVersion": version}, handle)

    def run_script(self, **env):
        environment = {"TMPDIR": str(self.scratch), **env}
        result = fake_tools.run_script(
            "bundle_zip.py", fake_directory=self.fakes, env=environment, cwd=self.work
        )
        self.assertEqual(list(self.scratch.iterdir()), [], "a scratch directory is left behind")
        return result

    def test_it_zips_unzips_verifies_and_prints_the_zip(self):
        result = self.run_script()
        zip_file = "dist/audio-router-1.2.3-rc.1-arm64.zip"
        self.assertEqual(result.code, 0, result.output)
        self.assertEqual(result.stdout.splitlines()[-1], zip_file)
        self.assertEqual(
            result.calls[0],
            f"ditto -c -k --norsrc --noextattr --keepParent dist/audio-router.app {zip_file}",
        )
        self.assertTrue(
            result.calls[1].startswith(f"ditto -x -k {zip_file} {self.scratch}/audio-router-zip.")
        )
        self.assertEqual(
            result.calls[2].replace(str(self.scratch), "<tmp>").split("audio-router-zip.")[0],
            "codesign --verify --deep --strict --verbose=2 <tmp>/",
        )
        self.assertTrue((self.work / zip_file).is_file())

    def test_an_old_zip_is_removed_first(self):
        old = self.work / "dist/audio-router-1.2.3-rc.1-arm64.zip"
        old.write_text("stale", encoding="utf-8")
        result = self.run_script()
        self.assertEqual(result.code, 0, result.output)
        self.assertNotEqual(old.read_text(encoding="latin-1"), "stale")

    def test_an_invalid_version_stops_before_ditto(self):
        self.write_app("1.2")
        result = self.run_script()
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [])
        self.assertIn("invalid version 1.2", result.stderr)

    def test_a_version_with_a_slash_is_invalid(self):
        self.write_app("1.2.3/../x")
        result = self.run_script()
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [])

    def test_a_missing_app(self):
        (self.work / "dist/audio-router.app/Contents/Info.plist").unlink()
        result = self.run_script()
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [])

    def test_the_prototype_in_the_zip_fails(self):
        entries = "audio-router.app/\naudio-router.app/Contents/MacOS/audio-router-proto"
        result = self.run_script(FAKE_ZIP_ENTRIES=entries)
        self.assertEqual(result.code, 1)
        self.assertIn("the zip must not contain audio-router-proto", result.stderr)
        self.assertEqual(len(result.calls), 1)

    def test_appledouble_entries_fail(self):
        for entry in (
            "audio-router.app/Contents/._Info.plist",
            "audio-router.app/._x",
            "__MACOSX/x",
        ):
            with self.subTest(entry=entry):
                result = self.run_script(FAKE_ZIP_ENTRIES=f"audio-router.app/\n{entry}")
                self.assertEqual(result.code, 1)
                self.assertIn("AppleDouble or __MACOSX entries", result.stderr)

    def test_a_name_that_only_contains_a_dot_underscore_is_fine(self):
        result = self.run_script(
            FAKE_ZIP_ENTRIES="audio-router.app/\naudio-router.app/Contents/a._b"
        )
        self.assertEqual(result.code, 0, result.output)

    def test_a_failing_zip_stops_with_the_code_of_ditto(self):
        result = self.run_script(FAKE_DITTO_FAIL="create")
        self.assertEqual(result.code, 5)

    def test_a_failing_unzip_stops_with_the_code_of_ditto(self):
        result = self.run_script(FAKE_DITTO_FAIL="extract")
        self.assertEqual(result.code, 6)

    def test_a_failing_signature_check_of_the_copy_fails_the_run_and_removes_the_copy(self):
        result = self.run_script(FAKE_VERIFY_STATUS="1")
        self.assertEqual(result.code, 1)
        self.assertEqual(result.stdout, "")

    def test_wrong_usage(self):
        result = fake_tools.run_script("bundle_zip.py", ["x"], fake_directory=self.fakes)
        self.assertEqual(result.code, 2)


if __name__ == "__main__":
    unittest.main()
