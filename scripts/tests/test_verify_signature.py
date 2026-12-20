# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of verify_signature.py with fake codesign, spctl and xcrun first on the PATH. They print
canned outputs, shaped after `codesign -dvv` of an ad hoc build (measured) and of a Developer ID
build (not measured here, taken from Apple's documented format). That the real tools print what
the fakes print is what the release run proves."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402

IDENTITY = "Developer ID Application: Test Person (TEAM123456)"

# The canned outputs come in the environment: FAKE_INFO, FAKE_ENTS, FAKE_SPCTL, and the statuses
# FAKE_VERIFY_STATUS, FAKE_SPCTL_STATUS and FAKE_STAPLER_STATUS.
FAKE_CODESIGN = """\
log_call()
if ARGS[0] == "--verify":
    sys.exit(int(os.environ.get("FAKE_VERIFY_STATUS", "0")))
if ARGS[0] == "-dvv":
    sys.stderr.write(os.environ["FAKE_INFO"] + "\\n")
    sys.exit(0)
if ARGS[0] == "-d":
    sys.stdout.write(os.environ["FAKE_ENTS"])
    sys.exit(0)
sys.exit(64)
"""
FAKE_SPCTL = """\
log_call()
sys.stderr.write(os.environ["FAKE_SPCTL"] + "\\n")
sys.exit(int(os.environ.get("FAKE_SPCTL_STATUS", "0")))
"""
FAKE_XCRUN = """\
log_call()
if ARGS[:2] != ["stapler", "validate"]:
    sys.exit(64)
sys.exit(int(os.environ.get("FAKE_STAPLER_STATUS", "0")))
"""

ENTS_HEAD = '<?xml version="1.0" encoding="UTF-8"?>'
EMPTY_ENTS = (
    ENTS_HEAD + '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
    '"https://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict></dict></plist>'
)
SANDBOX_ENTS = (
    ENTS_HEAD + '<plist version="1.0"><dict><key>com.apple.security.app-sandbox</key><true/>'
    "</dict></plist>"
)
AUDIO_ENTS = (
    ENTS_HEAD + '<plist version="1.0"><dict><key>com.apple.security.device.audio-input</key>'
    "<true/></dict></plist>"
)


def adhoc_info(app: Path) -> str:
    return f"""\
Executable={app}/Contents/MacOS/audio-router
Identifier=cloud.ostendorf.audio-router
Format=app bundle with Mach-O thin (arm64)
CodeDirectory v=20500 size=1234 flags=0x10002(adhoc,runtime) hashes=30+7 location=embedded
Signature=adhoc
Info.plist entries=12
TeamIdentifier=not set
Runtime Version=27.0.0
Sealed Resources version=2 rules=13 files=10
Internal requirements count=0 size=12"""


def devid_info(app: Path) -> str:
    return f"""\
Executable={app}/Contents/MacOS/audio-router
Identifier=cloud.ostendorf.audio-router
Format=app bundle with Mach-O thin (arm64)
CodeDirectory v=20500 size=1234 flags=0x10000(runtime) hashes=30+7 location=embedded
Signature size=9000
Authority={IDENTITY}
Authority=Developer ID Certification Authority
Authority=Apple Root CA
Timestamp=25 Nov 2026 at 12:00:00
Info.plist entries=12
TeamIdentifier=TEAM123456
Runtime Version=27.0.0
Sealed Resources version=2 rules=13 files=10
Internal requirements count=1 size=200"""


class Verify(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "codesign", FAKE_CODESIGN)
        fake_tools.install(self.fakes, "spctl", FAKE_SPCTL)
        fake_tools.install(self.fakes, "xcrun", FAKE_XCRUN)
        self.app = self.work / "audio-router.app"
        (self.app / "Contents" / "MacOS").mkdir(parents=True)
        self.adhoc = adhoc_info(self.app)
        self.devid = devid_info(self.app)
        self.notarized = f"{self.app}: accepted\nsource=Notarized Developer ID\norigin={IDENTITY}"

    def run_case(self, want_code: int, info: str, ents: str = EMPTY_ENTS, spctl: str = "", **env):
        environment = {"FAKE_INFO": info, "FAKE_ENTS": ents, "FAKE_SPCTL": spctl, **env}
        result = fake_tools.run_script(
            "verify_signature.py", [str(self.app)], fake_directory=self.fakes, env=environment
        )
        self.assertEqual(result.code, want_code, result.stderr)
        return result

    def test_ad_hoc_passes_the_default_level(self):
        result = self.run_case(0, self.adhoc)
        self.assertIn(f"codesign --verify --deep --strict --verbose=2 {self.app}", result.calls)
        self.assertIn("signature ok (any)", result.stdout)

    def test_no_entitlements_at_all_pass(self):
        self.run_case(0, self.adhoc, ents="")

    def test_developer_id_passes_the_default_level(self):
        self.run_case(0, self.devid)

    def test_a_failing_codesign_verify(self):
        self.run_case(1, self.adhoc, FAKE_VERIFY_STATUS="1")

    def test_no_hardened_runtime(self):
        result = self.run_case(1, self.adhoc.replace("(adhoc,runtime)", "(adhoc)"))
        self.assertIn("no hardened runtime flag", result.stderr)

    def test_no_hardened_runtime_on_developer_id(self):
        self.run_case(
            1,
            self.devid.replace("0x10000(runtime)", "0x0(none)"),
            VERIFY_SIGNATURE="developer-id",
        )

    def test_sandbox_entitlement(self):
        result = self.run_case(1, self.adhoc, ents=SANDBOX_ENTS)
        self.assertIn("sandbox entitlement", result.stderr)

    def test_entitlement_not_in_the_file(self):
        result = self.run_case(1, self.adhoc, ents=AUDIO_ENTS)
        self.assertIn("differ from Resources/AudioRouter.entitlements", result.stderr)

    def test_unreadable_entitlements(self):
        result = self.run_case(1, self.adhoc, ents="not a plist")
        self.assertIn("cannot read the signed entitlements", result.stderr)

    def test_a_number_is_not_a_boolean_in_the_entitlements(self):
        # The file holds no key, so an integer under a key never equals it, and 1 is not true.
        ents = (
            ENTS_HEAD + '<plist version="1.0"><dict><key>x</key><integer>1</integer></dict></plist>'
        )
        result = self.run_case(1, self.adhoc, ents=ents)
        self.assertIn("differ from Resources/AudioRouter.entitlements", result.stderr)

    def test_malformed_xml_is_not_a_traceback(self):
        result = self.run_case(1, self.adhoc, ents="<plist><dict></plist>")
        self.assertIn("cannot read the signed entitlements", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_output_of_only_newlines_counts_as_no_entitlements(self):
        self.run_case(0, self.adhoc, ents="\n\n")

    def test_the_runtime_flag_must_be_on_the_code_directory_line(self):
        info = self.adhoc.replace("(adhoc,runtime)", "(adhoc\nruntime)")
        self.run_case(1, info)

    def test_the_entitlements_compare_ignores_order_and_whitespace(self):
        spaced = ENTS_HEAD + '\n<plist version="1.0">\n  <dict>\n  </dict>\n</plist>\n'
        self.run_case(0, self.adhoc, ents=spaced)

    def test_unknown_level(self):
        self.run_case(2, self.adhoc, VERIFY_SIGNATURE="release")

    def test_developer_id_level(self):
        result = self.run_case(0, self.devid, VERIFY_SIGNATURE="developer-id")
        self.assertIn(f"signature ok (developer-id: {IDENTITY})", result.stdout)

    def test_developer_id_level_with_the_identity(self):
        self.run_case(0, self.devid, VERIFY_SIGNATURE="developer-id", SIGNING_IDENTITY=IDENTITY)

    def test_developer_id_level_other_identity(self):
        other = "Developer ID Application: Someone Else (OTHER12345)"
        self.run_case(1, self.devid, VERIFY_SIGNATURE="developer-id", SIGNING_IDENTITY=other)

    def test_developer_id_level_rejects_ad_hoc(self):
        self.run_case(1, self.adhoc, VERIFY_SIGNATURE="developer-id")

    def test_developer_id_level_no_timestamp(self):
        self.run_case(
            1, self.devid.replace("Timestamp=", "Signed Time="), VERIFY_SIGNATURE="developer-id"
        )

    def test_developer_id_level_apple_development_leaf(self):
        info = self.devid.replace(
            "Authority=Developer ID Application:", "Authority=Apple Development:"
        )
        self.run_case(1, info, VERIFY_SIGNATURE="developer-id")

    def test_developer_id_level_no_intermediate(self):
        info = self.devid.replace(
            "Authority=Developer ID Certification Authority",
            "Authority=Apple Worldwide Developer Relations",
        )
        self.run_case(1, info, VERIFY_SIGNATURE="developer-id")

    def test_developer_id_level_no_root(self):
        self.run_case(
            1,
            self.devid.replace("Authority=Apple Root CA", "Authority=Other"),
            VERIFY_SIGNATURE="developer-id",
        )

    def test_developer_id_level_skips_gatekeeper(self):
        result = self.run_case(0, self.devid, VERIFY_SIGNATURE="developer-id")
        self.assertEqual([c for c in result.calls if c.startswith(("spctl ", "xcrun "))], [])

    def test_notarized_level(self):
        result = self.run_case(0, self.devid, spctl=self.notarized, VERIFY_SIGNATURE="notarized")
        self.assertIn(f"spctl -a -vvv -t exec {self.app}", result.calls)
        self.assertIn(f"xcrun stapler validate {self.app}", result.calls)
        self.assertIn("source=Notarized Developer ID", result.stdout)

    def test_notarized_level_not_notarized(self):
        self.run_case(
            1,
            self.devid,
            spctl=self.notarized.replace("Notarized Developer ID", "Developer ID"),
            VERIFY_SIGNATURE="notarized",
        )

    def test_notarized_level_gatekeeper_rejects(self):
        result = self.run_case(
            1,
            self.devid,
            spctl=f"{self.app}: rejected",
            VERIFY_SIGNATURE="notarized",
            FAKE_SPCTL_STATUS="3",
        )
        self.assertIn("Gatekeeper rejects the app", result.stderr)

    def test_notarized_level_gatekeeper_disabled(self):
        self.run_case(
            1,
            self.devid,
            spctl=f"{self.app}: accepted\noverride=security disabled",
            VERIFY_SIGNATURE="notarized",
        )

    def test_notarized_level_no_stapled_ticket(self):
        self.run_case(
            1,
            self.devid,
            spctl=self.notarized,
            VERIFY_SIGNATURE="notarized",
            FAKE_STAPLER_STATUS="65",
        )

    def test_notarized_level_rejects_ad_hoc(self):
        self.run_case(1, self.adhoc, spctl=self.notarized, VERIFY_SIGNATURE="notarized")

    def test_wrong_usage(self):
        result = fake_tools.run_script("verify_signature.py", [], fake_directory=self.fakes)
        self.assertEqual(result.code, 2)


if __name__ == "__main__":
    unittest.main()
