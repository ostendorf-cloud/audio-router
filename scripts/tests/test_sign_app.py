# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of sign_app.py with a fake codesign first on the PATH that logs its calls: the ad hoc and
the Developer ID arguments, the hardened runtime on every call, the order of nested code, and that
a required signature never falls back to ad hoc. The real codesign is never involved: that a
Developer ID signature is valid is what the release run proves."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402

ENTITLEMENTS = ROOT / "Resources" / "AudioRouter.entitlements"
IDENTITY = "Developer ID Application: Test Person (TEAM123456)"
VERIFY = "codesign --verify --deep --strict --verbose=2 <dir>/audio-router.app"


def ad_hoc_call() -> str:
    return (
        "codesign --force --options runtime --entitlements <ent> --sign - --timestamp=none "
        "<dir>/audio-router.app"
    )


def developer_id_call(extra: str = "") -> str:
    return (
        f"codesign --force --options runtime --entitlements <ent> --sign {IDENTITY} --timestamp"
        f"{extra} <dir>/audio-router.app"
    )


class Sign(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "codesign", "log_call()\n")
        self.app = self.work / "audio-router.app"
        (self.app / "Contents" / "MacOS").mkdir(parents=True)
        (self.app / "Contents" / "MacOS" / "audio-router").touch()

    def run_case(self, want_code: int, want_calls: list[str], env=None, app: Path | None = None):
        result = fake_tools.run_script(
            "sign_app.py", [str(app or self.app)], fake_directory=self.fakes, env=env
        )
        calls = [
            call.replace(str(self.work), "<dir>").replace(str(ENTITLEMENTS), "<ent>")
            for call in result.calls
        ]
        self.assertEqual(result.code, want_code, result.stderr)
        self.assertEqual(calls, want_calls)
        return result

    def test_ad_hoc_without_an_identity(self):
        self.run_case(0, [ad_hoc_call(), VERIFY])

    def test_ad_hoc_when_not_required(self):
        self.run_case(
            0, [ad_hoc_call(), VERIFY], {"SIGNING_REQUIRED": "false", "SIGNING_IDENTITY": ""}
        )

    def test_developer_id_with_timestamp(self):
        self.run_case(
            0,
            [developer_id_call(), VERIFY],
            {"SIGNING_IDENTITY": IDENTITY, "SIGNING_REQUIRED": "true"},
        )

    def test_developer_id_from_a_keychain(self):
        keychain = self.work / "k.keychain-db"
        self.run_case(
            0,
            [developer_id_call(" --keychain <dir>/k.keychain-db"), VERIFY],
            {"SIGNING_IDENTITY": IDENTITY, "SIGNING_KEYCHAIN": str(keychain)},
        )

    def test_required_without_an_identity_never_signs_ad_hoc(self):
        self.run_case(1, [], {"SIGNING_REQUIRED": "true"})

    def test_required_with_an_empty_identity_never_signs_ad_hoc(self):
        self.run_case(1, [], {"SIGNING_REQUIRED": "true", "SIGNING_IDENTITY": ""})

    def test_an_identity_that_is_not_developer_id(self):
        self.run_case(1, [], {"SIGNING_IDENTITY": "Apple Development: Test Person (ABC)"})

    def test_an_invalid_signing_required(self):
        self.run_case(1, [], {"SIGNING_REQUIRED": "yes"})

    def test_nested_code_first_deepest_first_without_entitlements(self):
        contents = self.app / "Contents"
        (contents / "Frameworks/Outer.framework/Versions/A/Frameworks/Inner.framework").mkdir(
            parents=True
        )
        (contents / "PlugIns/Ext.appex/Contents/MacOS").mkdir(parents=True)
        (contents / "Frameworks/libextra.dylib").touch()
        nested = [
            "Frameworks/Outer.framework/Versions/A/Frameworks/Inner.framework",
            "Frameworks/Outer.framework",
            "Frameworks/libextra.dylib",
            "PlugIns/Ext.appex",
        ]
        want = [
            f"codesign --force --options runtime --sign {IDENTITY} --timestamp "
            f"<dir>/audio-router.app/Contents/{path}"
            for path in nested
        ]
        self.run_case(0, [*want, developer_id_call(), VERIFY], {"SIGNING_IDENTITY": IDENTITY})

    def test_every_signing_call_has_the_hardened_runtime(self):
        (self.app / "Contents/Frameworks/A.framework").mkdir(parents=True)
        result = fake_tools.run_script(
            "sign_app.py",
            [str(self.app)],
            fake_directory=self.fakes,
            env={"SIGNING_IDENTITY": IDENTITY},
        )
        signing = [call for call in result.calls if call.startswith("codesign --force")]
        self.assertEqual(len(signing), 2)
        for call in signing:
            self.assertIn("--options runtime", call)

    def test_a_trailing_slash_is_dropped(self):
        result = fake_tools.run_script("sign_app.py", [f"{self.app}/"], fake_directory=self.fakes)
        self.assertEqual(result.code, 0, result.stderr)
        self.assertTrue(result.calls[-1].endswith(f"{self.app}"))

    def test_a_missing_app_fails(self):
        self.run_case(1, [], app=self.work / "missing.app")

    def test_a_failing_codesign_stops_the_run_with_its_code(self):
        fake_tools.install(self.fakes, "codesign", "log_call()\nsys.exit(3)\n")
        result = fake_tools.run_script("sign_app.py", [str(self.app)], fake_directory=self.fakes)
        self.assertEqual(result.code, 3)
        self.assertEqual(len(result.calls), 1)

    def test_wrong_usage(self):
        self.assertEqual(
            fake_tools.run_script("sign_app.py", [], fake_directory=self.fakes).code, 2
        )


if __name__ == "__main__":
    unittest.main()
