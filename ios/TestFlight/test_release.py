"""Exercise packaging with a fake archive and a disposable, local EC key."""

import os
import plistlib
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import release


@unittest.skipUnless(sys.platform == "darwin", "Requires Apple Command Line Tools")
class ArchiveSignatureTests(unittest.TestCase):
    def test_real_signature_has_only_expected_entitlement(self):
        with tempfile.TemporaryDirectory() as folder:
            binary = Path(folder) / "Fixture"
            subprocess.run(["xcrun", "clang", "-x", "c", "-", "-o", str(binary)],
                           input=b"int main(void) { return 0; }", check=True)
            entitlements = Path(__file__).resolve().parents[1] / "TaskZen/TaskZen.entitlements"
            subprocess.run(["/usr/bin/codesign", "--force", "--sign", "-", "--timestamp=none",
                            "--generate-entitlement-der", "--entitlements", str(entitlements), str(binary)], check=True)
            self.assertEqual(release.archive_entitlements(binary), {"com.apple.developer.applesignin": ["Default"]})


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.temp = Path(scratch.name)
        self.app = self.temp / "TaskZen.xcarchive/Products/Applications/TaskZen.app"
        self.app.mkdir(parents=True)
        self.info = {
            "CFBundleIdentifier": "com.schaafd.TaskZen",
            "CFBundleShortVersionString": "1.0",
            "CFBundleVersion": "12.3",
            "CFBundleDisplayName": "Task Zen",
            "CFBundleExecutable": "TaskZen",
            "DTPlatformName": "iphoneos",
            "UIBackgroundModes": ["audio"],
            "ITSAppUsesNonExemptEncryption": False,
            "NSRemindersFullAccessUsageDescription": "Sync the selected list.",
        }
        self.write_info()
        privacy = {"NSPrivacyTracking": False, "NSPrivacyCollectedDataTypes": []}
        (self.app / "PrivacyInfo.xcprivacy").write_bytes(plistlib.dumps(privacy))
        for name in ["TaskZen", "Assets.car", *release.MEDIA]:
            (self.app / name).write_bytes(b"fixture")
        (self.app / "TaskZen").chmod(0o700)
        self.metadata = self.app / "Metadata.appintents/extract.actionsdata"
        self.metadata.parent.mkdir()
        self.metadata.write_bytes(" ".join(release.INTENTS).encode())
        entitlements = patch("release.archive_entitlements", return_value={"com.apple.developer.applesignin": ["Default"]})
        self.entitlements = entitlements.start()
        self.addCleanup(entitlements.stop)
        self.summary = self.temp / "summary.md"
        self.env = {
            "GITHUB_REF": "refs/heads/codex/task-zen",
            "GITHUB_REPOSITORY": "Schaafd/todo_cli",
            "GITHUB_ACTOR": "Schaafd",
            "GITHUB_TRIGGERING_ACTOR": "Schaafd",
            "GITHUB_JOB": "upload",
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_RUN_NUMBER": "12",
            "GITHUB_RUN_ATTEMPT": "3",
            "GITHUB_SHA": "a" * 40,
            "GITHUB_STEP_SUMMARY": str(self.summary),
            "RUNNER_ENVIRONMENT": "github-hosted",
            "RUNNER_TEMP": str(self.temp),
            "ASC_KEY_ID": "TESTKEY123",
            "ASC_ISSUER_ID": "00000000-0000-4000-a000-000000000000",
        }
        env = patch.dict(os.environ, self.env, clear=True)
        env.start()
        self.addCleanup(env.stop)

    def write_info(self):
        (self.app / "Info.plist").write_bytes(plistlib.dumps(self.info))

    def test_verify_works_without_apple_access(self):
        with patch("subprocess.run") as child:
            release.run(upload=False)
            child.assert_not_called()
        self.assertIn("Task Zen 1.0 (12.3)", self.summary.read_text())

    def test_invalid_app_never_reaches_distribution(self):
        for field in self.info.keys() - {"CFBundleShortVersionString"}:
            with self.subTest(field=field), patch("release.distribute") as export, patch.dict(self.info, {field: ""}):
                self.write_info()
                with self.assertRaises(SystemExit):
                    release.run(upload=True)
                export.assert_not_called()

    def test_missing_music_or_extra_test_files_are_rejected(self):
        for name in ["TaskZenTests.xctest", "workspace.md", "extra.p8", "test.p12", "Plus.storekit", "source.metal"]:
            with self.subTest(name=name):
                (self.app / name).touch()
                with self.assertRaises(SystemExit):
                    release.run(upload=False)
                (self.app / name).unlink()
        for name in ["Tarn.m4a", "Rain.m4a", "Satie.m4a", "Drop.wav", "default.metallib", "Waterlily.jpg"]:
            with self.subTest(name=name):
                (self.app / name).unlink()
                with self.assertRaises(SystemExit):
                    release.run(upload=False)
                (self.app / name).write_bytes(b"fixture")

    def test_required_apple_capabilities_before_export(self):
        with patch("release.distribute") as export:
            for value in [{}, {"com.apple.developer.applesignin": []},
                          {"com.apple.developer.applesignin": ["Default"], "get-task-allow": True}]:
                self.entitlements.return_value = value
                with self.assertRaisesRegex(SystemExit, "Sign in with Apple"):
                    release.run(upload=True)
            self.metadata.write_bytes(b"AddZenTask")
            with self.assertRaisesRegex(SystemExit, "ShowZenList"):
                release.run(upload=True)
            self.metadata.unlink()
            with self.assertRaisesRegex(SystemExit, "App Intents"):
                release.run(upload=True)
            export.assert_not_called()

    def test_blocks_untrusted_sources_and_bad_credentials(self):
        for field in [
            "GITHUB_REPOSITORY",
            "GITHUB_REF",
            "GITHUB_ACTOR",
            "GITHUB_TRIGGERING_ACTOR",
            "GITHUB_EVENT_NAME",
            "GITHUB_JOB",
            "RUNNER_ENVIRONMENT",
            "ASC_KEY_ID",
            "ASC_ISSUER_ID",
        ]:
            with (
                self.subTest(field=field),
                patch.dict(os.environ, {field: "unknown"}),
                patch("subprocess.run") as child,
            ):
                with self.assertRaisesRegex(SystemExit, "Unexpected|Missing or invalid"):
                    release.run(upload=True)
                child.assert_not_called()
        with self.assertRaisesRegex(SystemExit, "original"):
            release.run(upload=True)

    def test_corrupt_key_removed(self):
        os.environ["ASC_PRIVATE_KEY"] = "-----BEGIN PRIVATE KEY-----\ninvalid\n-----END PRIVATE KEY-----"
        with self.assertRaisesRegex(SystemExit, "Invalid App Store"):
            release.run(upload=True)
        self.assertEqual(list(self.temp.rglob("*.p8")), [])

    def check_export(self, fail=False):
        secret = subprocess.check_output(
            ["/usr/bin/openssl", "genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:prime256v1"],
            text=True,
        )
        os.environ["ASC_PRIVATE_KEY"] = secret
        real_run = subprocess.run
        paths = []

        def intercept(args, **kwargs):
            self.assertFalse(any(name.startswith("ASC_") for name in os.environ))
            self.assertNotIn(secret.strip(), " ".join(args))
            if args[0] == "/usr/bin/openssl":
                return real_run(args, **kwargs)
            self.assertEqual(args[:2], ["xcodebuild", "-exportArchive"])
            self.assertTrue(kwargs["check"])
            key = Path(args[args.index("-authenticationKeyPath") + 1])
            paths.append(key)
            self.assertEqual(key.parent.parent, self.temp)
            self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(key.parent.stat().st_mode), 0o700)
            self.assertTrue(key.read_text().strip() == secret.strip())
            options = plistlib.loads(Path(args[args.index("-exportOptionsPlist") + 1]).read_bytes())
            self.assertIs(options["testFlightInternalTestingOnly"], True)
            self.assertEqual(options["method"], "app-store-connect")
            self.assertEqual(options["destination"], "upload")
            self.assertEqual(options["signingStyle"], "automatic")
            if fail:
                raise subprocess.CalledProcessError(1, ["xcodebuild"])

        with patch("subprocess.run", side_effect=intercept):
            if fail:
                with self.assertRaises(subprocess.CalledProcessError):
                    release.run(upload=True)
                self.assertFalse(self.summary.exists())
            else:
                release.run(upload=True)
                self.assertIn("internal TestFlight", self.summary.read_text())
        self.assertEqual(len(paths), 1)
        self.assertFalse(paths[0].parent.exists())

    def test_internal_only_upload(self):
        self.check_export()

    def test_export_failure_cleans_up(self):
        self.check_export(fail=True)


if __name__ == "__main__":
    unittest.main()
