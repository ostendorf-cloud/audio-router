# Copyright 2026 Simon Ostendorf
# SPDX-License-Identifier: Apache-2.0
"""Tests of notarize.py and bundle_notarize.py with a fake xcrun and a fake sleep first on the PATH
that log their calls. The API key values are fake sentinels. The tests check the notarytool and
stapler calls, polling until Accepted, the timeout that prints the id, resuming an id without an
upload, that a rejection prints the notary log and staples nothing, that a missing secret fails
before any call, that no secret value reaches stdout or stderr, and that the decoded key is 0600
while in use and gone after every run. That Apple accepts the zip is what the release run proves."""

import base64
import plistlib
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "tests"))

import fake_tools  # noqa: E402

KEY_CONTENT = "-----BEGIN PRIVATE KEY-----\nFAKE-P8-SENTINEL-5ca1ab1e\n-----END PRIVATE KEY-----"
KEY_BASE64 = base64.b64encode(KEY_CONTENT.encode()).decode()
KEY_ID = "FAKEKEYID-SENTINEL-77"
ISSUER_ID = "FAKE-ISSUER-SENTINEL-0000-1111"
ID = "11111111-2222-3333-4444-555555555555"

# submit prints the id and exits with FAKE_SUBMIT_EXIT. FAKE_SUBMIT_OUTPUT=none prints no JSON at
# all. info prints the next status of FAKE_INFO_SEQ (words, "_" stands for a space, the last one
# repeats) and exits with FAKE_INFO_EXIT. submit and info check the key file they get.
FAKE_XCRUN = """\
import json
import stat

log_call()
key = ARGS[ARGS.index("--key") + 1] if "--key" in ARGS else ""


def check_key(name):
    with open(key, encoding="utf-8") as handle:
        if handle.read() != os.environ["FAKE_KEY_CONTENT"]:
            print(name + ": wrong key content", file=sys.stderr)
            sys.exit(3)
    if stat.S_IMODE(os.stat(key).st_mode) != 0o600:
        print(name + ": key is not 0600", file=sys.stderr)
        sys.exit(3)
    if stat.S_IMODE(os.stat(os.path.dirname(key)).st_mode) != 0o700:
        print(name + ": folder is not 0700", file=sys.stderr)
        sys.exit(3)


command = ARGS[0] + " " + ARGS[1]
if command == "notarytool submit":
    check_key("submit")
    if os.environ.get("FAKE_SUBMIT_OUTPUT") != "none":
        answer = {"id": "11111111-2222-3333-4444-555555555555", "message": "Upload successful"}
        print(json.dumps({**answer, "path": "x.zip"}))
    sys.exit(int(os.environ.get("FAKE_SUBMIT_EXIT", "0")))
elif command == "notarytool info":
    check_key("info")
    code = int(os.environ.get("FAKE_INFO_EXIT", "0"))
    if code:
        sys.exit(code)
    count_file = os.environ["FAKE_COUNT"]
    try:
        with open(count_file, encoding="utf-8") as handle:
            count = int(handle.read())
    except FileNotFoundError:
        count = 0
    count += 1
    with open(count_file, "w", encoding="utf-8") as handle:
        handle.write(str(count))
    sequence = os.environ.get("FAKE_INFO_SEQ", "Accepted").split()
    status = sequence[min(count, len(sequence)) - 1].replace("_", " ")
    answer = {"createdDate": "2026-01-01T00:00:00Z", "id": ARGS[2], "name": "x.zip"}
    print(json.dumps({**answer, "status": status}))
elif command == "notarytool log":
    message = "The binary is not signed with a valid Developer ID certificate."
    print(json.dumps({"issues": [{"message": message}]}))
elif command in ("stapler staple", "stapler validate"):
    sys.exit(int(os.environ.get("FAKE_STAPLER_EXIT", "0")))
else:
    sys.exit(64)
"""

AUTH = f"--key <tmp>/AuthKey.p8 --key-id {KEY_ID} --issuer {ISSUER_ID}"
SUBMIT = f"xcrun notarytool submit <dir>/audio-router-1.2.3-arm64.zip {AUTH} --output-format json"
INFO = f"xcrun notarytool info {ID} {AUTH} --output-format json"
NAP = "sleep 30"
STAPLE = [
    "xcrun stapler staple <dir>/audio-router.app",
    "xcrun stapler validate <dir>/audio-router.app",
]
LOG = f"xcrun notarytool log {ID} {AUTH}"


class Notarize(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "xcrun", FAKE_XCRUN)
        # A fake sleep logs the wait and returns at once.
        fake_tools.install(self.fakes, "sleep", "log_call()\n")
        self.runner_temp = self.work / "runner-temp"
        self.runner_temp.mkdir()
        self.app = self.work / "audio-router.app"
        (self.app / "Contents" / "MacOS").mkdir(parents=True)
        self.zip = self.work / "audio-router-1.2.3-arm64.zip"
        self.zip.touch()

    def environment(self, **env):
        return {
            "RUNNER_TEMP": str(self.runner_temp),
            "APPLE_NOTARY_KEY_ID": KEY_ID,
            "APPLE_NOTARY_ISSUER_ID": ISSUER_ID,
            "APPLE_NOTARY_KEY_P8_BASE64": KEY_BASE64,
            "FAKE_KEY_CONTENT": KEY_CONTENT,
            "FAKE_COUNT": str(self.work / "info-count"),
            **env,
        }

    def run_case(self, want_code: int, want_calls: list[str], **env):
        result = fake_tools.run_script(
            "notarize.py",
            [str(self.zip), str(self.app)],
            fake_directory=self.fakes,
            env=self.environment(**env),
        )
        calls = []
        for call in result.calls:
            call = call.replace(str(self.work), "<dir>")
            calls.append(re.sub(r"<dir>/runner-temp/audio-router-signing\.\w+/", "<tmp>/", call))
        self.assertEqual(result.code, want_code, result.output)
        self.assertEqual(calls, want_calls)
        for secret in ("FAKE-P8-SENTINEL-5ca1ab1e", KEY_BASE64, KEY_ID, ISSUER_ID):
            self.assertNotIn(secret, result.output, "a secret value is in the output")
        self.assertEqual(list(self.runner_temp.iterdir()), [], "files left in RUNNER_TEMP")
        return result

    def test_accepted_at_the_first_poll(self):
        self.run_case(0, [SUBMIT, INFO, *STAPLE])

    def test_accepted_after_two_polls(self):
        self.run_case(
            0,
            [SUBMIT, INFO, NAP, INFO, NAP, INFO, *STAPLE],
            FAKE_INFO_SEQ="In_Progress In_Progress Accepted",
        )

    def test_invalid_prints_the_log_and_staples_nothing(self):
        result = self.run_case(1, [SUBMIT, INFO, LOG], FAKE_INFO_SEQ="Invalid")
        self.assertIn("The binary is not signed", result.output)
        self.assertIn("notarization failed: status 'Invalid'", result.stderr)

    def test_rejected_after_a_wait_prints_the_log(self):
        self.run_case(1, [SUBMIT, INFO, NAP, INFO, LOG], FAKE_INFO_SEQ="In_Progress Rejected")

    def test_timeout_prints_the_id_and_keeps_the_submission(self):
        result = self.run_case(
            1,
            [SUBMIT, INFO, NAP, INFO, NAP, INFO],
            FAKE_INFO_SEQ="In_Progress",
            NOTARY_TIMEOUT="60s",
        )
        self.assertIn(f"submission {ID} may still be processing", result.stderr)
        self.assertIn(f"NOTARY_SUBMISSION_ID={ID}", result.stderr)

    def test_timeout_with_a_minute_suffix_and_a_custom_interval(self):
        self.run_case(
            1,
            [SUBMIT, INFO, "sleep 600", INFO],
            FAKE_INFO_SEQ="In_Progress",
            NOTARY_TIMEOUT="10m",
            NOTARY_POLL_INTERVAL="600",
        )

    def test_resume_skips_the_upload_and_accepts_by_id(self):
        self.run_case(
            0,
            [INFO, NAP, INFO, *STAPLE],
            NOTARY_SUBMISSION_ID=ID,
            FAKE_INFO_SEQ="In_Progress Accepted",
        )

    def test_resume_of_a_rejected_id_prints_the_log(self):
        self.run_case(1, [INFO, LOG], NOTARY_SUBMISSION_ID=ID, FAKE_INFO_SEQ="Invalid")

    def test_resume_needs_no_zip(self):
        self.zip.unlink()
        self.run_case(0, [INFO, *STAPLE], NOTARY_SUBMISSION_ID=ID)

    def test_a_missing_zip_fails_before_any_call(self):
        self.zip.unlink()
        self.run_case(1, [])

    def test_a_submission_id_that_is_no_uuid_fails_before_any_call(self):
        self.run_case(1, [], NOTARY_SUBMISSION_ID="not-an-id")

    def test_five_failed_polls_in_a_row_give_up(self):
        result = self.run_case(
            1, [SUBMIT, INFO, NAP, INFO, NAP, INFO, NAP, INFO, NAP, INFO], FAKE_INFO_EXIT="1"
        )
        self.assertIn(f"NOTARY_SUBMISSION_ID={ID}", result.stderr)

    def test_upload_failure_stops_before_polling(self):
        self.run_case(1, [SUBMIT], FAKE_SUBMIT_OUTPUT="none", FAKE_SUBMIT_EXIT="1")

    def test_upload_without_an_id_stops_before_polling(self):
        self.run_case(1, [SUBMIT], FAKE_SUBMIT_OUTPUT="none")

    def test_invalid_timeout_fails_before_any_call(self):
        self.run_case(1, [], NOTARY_TIMEOUT="soon")

    def test_zero_poll_interval_fails_before_any_call(self):
        self.run_case(1, [], NOTARY_POLL_INTERVAL="0")

    def test_staple_fails_with_its_exit_code(self):
        self.run_case(65, [SUBMIT, INFO, STAPLE[0]], FAKE_STAPLER_EXIT="65")

    def test_a_missing_secret_fails_before_any_call(self):
        for name in ("APPLE_NOTARY_KEY_ID", "APPLE_NOTARY_ISSUER_ID", "APPLE_NOTARY_KEY_P8_BASE64"):
            with self.subTest(name=name):
                result = self.run_case(1, [], **{name: ""})
                self.assertIn(f"{name} is empty", result.stderr)

    def test_not_a_p8_key(self):
        bad = base64.b64encode(b"not a key").decode()
        result = self.run_case(1, [], APPLE_NOTARY_KEY_P8_BASE64=bad)
        self.assertIn("does not decode to a .p8 private key", result.stderr)
        self.assertNotIn("notarization failed", result.output)

    def test_invalid_base64(self):
        result = self.run_case(1, [], APPLE_NOTARY_KEY_P8_BASE64="***")
        self.assertIn("is not valid base64", result.stderr)

    def test_not_an_app_bundle(self):
        self.app = self.work / "missing.app"
        self.run_case(1, [])

    def test_wrong_usage(self):
        self.assertEqual(
            fake_tools.run_script("notarize.py", [], fake_directory=self.fakes).code, 2
        )


class BundleNotarize(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "xcrun", FAKE_XCRUN)
        fake_tools.install(self.fakes, "sleep", "log_call()\n")
        self.runner_temp = self.work / "runner-temp"
        self.runner_temp.mkdir()
        self.app = self.work / "dist" / "audio-router.app"
        (self.app / "Contents").mkdir(parents=True)
        with (self.app / "Contents" / "Info.plist").open("wb") as handle:
            plistlib.dump({"ARFullVersion": "1.2.3-rc.1"}, handle)

    def run_script(self):
        environment = {
            "RUNNER_TEMP": str(self.runner_temp),
            "APPLE_NOTARY_KEY_ID": KEY_ID,
            "APPLE_NOTARY_ISSUER_ID": ISSUER_ID,
            "APPLE_NOTARY_KEY_P8_BASE64": KEY_BASE64,
            "FAKE_KEY_CONTENT": KEY_CONTENT,
            "FAKE_COUNT": str(self.work / "info-count"),
        }
        return fake_tools.run_script(
            "bundle_notarize.py", fake_directory=self.fakes, env=environment, cwd=self.work
        )

    def test_it_notarizes_the_zip_named_after_the_version(self):
        (self.work / "dist" / "audio-router-1.2.3-rc.1-arm64.zip").touch()
        result = self.run_script()
        self.assertEqual(result.code, 0, result.output)
        self.assertTrue(
            result.calls[0].startswith(
                "xcrun notarytool submit dist/audio-router-1.2.3-rc.1-arm64.zip "
            )
        )
        self.assertEqual(result.calls[-1], "xcrun stapler validate dist/audio-router.app")

    def test_a_missing_zip_fails(self):
        result = self.run_script()
        self.assertEqual(result.code, 1)
        self.assertIn("no zip at dist/audio-router-1.2.3-rc.1-arm64.zip", result.stderr)

    def test_a_missing_app_fails(self):
        (self.app / "Contents" / "Info.plist").unlink()
        result = self.run_script()
        self.assertEqual(result.code, 1)
        self.assertEqual(result.calls, [])
        self.assertIn("cannot read ARFullVersion", result.stderr)


class Signals(unittest.TestCase):
    """A canceled CI job sends SIGTERM. The decoded .p8 must not stay on disk."""

    def test_sigterm_and_sighup_remove_the_decoded_key(self):
        for number in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=number.name), tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                fakes = work / "bin"
                fakes.mkdir()
                runner_temp = work / "runner-temp"
                runner_temp.mkdir()
                marker = work / "started"
                fake_tools.install(
                    fakes,
                    "xcrun",
                    f"""\
log_call()
open({str(marker)!r}, "w").close()
import time
time.sleep(60)
""",
                )
                app = work / "audio-router.app"
                (app / "Contents").mkdir(parents=True)
                zip_file = work / "a.zip"
                zip_file.touch()
                (work / "calls").touch()
                environment = fake_tools.build_environment(
                    fakes,
                    work / "calls",
                    {
                        "RUNNER_TEMP": str(runner_temp),
                        "APPLE_NOTARY_KEY_ID": KEY_ID,
                        "APPLE_NOTARY_ISSUER_ID": ISSUER_ID,
                        "APPLE_NOTARY_KEY_P8_BASE64": KEY_BASE64,
                    },
                )
                process = subprocess.Popen(
                    [
                        sys.executable,
                        str(fake_tools.SCRIPTS / "notarize.py"),
                        str(zip_file),
                        str(app),
                    ],
                    env=environment,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                self.addCleanup(process.kill)
                for _ in range(200):
                    if marker.exists():
                        break
                    time.sleep(0.05)
                self.assertTrue(marker.exists(), "the fake xcrun never started")
                self.assertTrue(any(runner_temp.iterdir()), "the key folder should exist now")
                process.send_signal(number)
                self.assertEqual(process.wait(timeout=30), 128 + number)
                self.assertEqual(list(runner_temp.iterdir()), [], "the key files are left behind")


class MissingTool(unittest.TestCase):
    """A tool that is not installed is a failing tool, not a crash."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.fakes = self.work / "bin"
        self.fakes.mkdir()
        fake_tools.install(self.fakes, "sleep", "log_call()\n")
        self.runner_temp = self.work / "runner-temp"
        self.runner_temp.mkdir()
        self.app = self.work / "audio-router.app"
        (self.app / "Contents").mkdir(parents=True)
        self.zip = self.work / "a.zip"
        self.zip.touch()

    def run_script(self, **env):
        environment = {
            "RUNNER_TEMP": str(self.runner_temp),
            "APPLE_NOTARY_KEY_ID": KEY_ID,
            "APPLE_NOTARY_ISSUER_ID": ISSUER_ID,
            "APPLE_NOTARY_KEY_P8_BASE64": KEY_BASE64,
            # Only the fake sleep is on the PATH, so xcrun is not found.
            "PATH": str(self.fakes),
            **env,
        }
        return fake_tools.run_script("notarize.py", [str(self.zip), str(self.app)], env=environment)

    def test_a_missing_xcrun_fails_the_upload(self):
        result = self.run_script()
        self.assertEqual(result.code, 1)
        self.assertIn("xcrun: command not found", result.stderr)
        self.assertIn("the upload failed", result.stderr)
        self.assertEqual(list(self.runner_temp.iterdir()), [])

    def test_a_missing_xcrun_is_a_failed_poll_that_gives_up_with_the_id(self):
        result = self.run_script(NOTARY_SUBMISSION_ID=ID)
        self.assertEqual(result.code, 1)
        self.assertIn("5 in a row", result.stderr)
        self.assertIn(f"NOTARY_SUBMISSION_ID={ID}", result.stderr)
        self.assertEqual(result.calls, ["sleep 30"] * 4)

    def test_a_missing_runner_temp_folder_is_not_reported_as_a_missing_tool(self):
        result = self.run_script(RUNNER_TEMP=str(self.work / "nowhere"))
        self.assertEqual(result.code, 1)
        self.assertNotIn("command not found", result.stderr)


if __name__ == "__main__":
    unittest.main()
