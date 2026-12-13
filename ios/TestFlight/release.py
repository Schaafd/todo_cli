"""Inspect a Task Zen iPhone archive and optionally send it to internal TestFlight."""

import argparse
import os
import plistlib
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

BUNDLE = "com.schaafd.TaskZen"
REPOSITORY = "Schaafd/todo_cli"
BRANCH = "refs/heads/codex/task-zen"
MEDIA = [
    "Bloom.wav", "Bowl.wav", "Drop.wav", "default.metallib", "Aurora.jpg", "Crane.jpg", "Egret.jpg",
    "Fox.jpg", "Terraces.jpg", "Waterlily.jpg",
    "Brook.m4a", "Cello.m4a", "Coast.m4a", "Cricket.m4a", "Dawn.m4a", "Goldberg.m4a",
    "Hearth.m4a", "Nocturne.m4a", "Prelude.m4a", "Rain.m4a", "Satie.m4a", "Waltz.m4a",
] + [
    scene + ending for scene in ("Tarn", "Tide", "Grove", "Dune") for ending in (".jpg", "Wide.jpg", ".m4a")
]
INTENTS = ("AddZenTask", "ShowZenList", "OpenZenProject", "OpenZenTask", "CompleteZenTask", "SearchZenTasks", "FocusZen")


def archive_entitlements(app):
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", str(app)], check=True)
    raw = subprocess.check_output(["/usr/bin/codesign", "-d", "--xml", "--entitlements", "-", str(app)])
    return plistlib.loads(raw)


def check_archive(archive, build):
    app = archive / "Products/Applications/TaskZen.app"
    if list(app.parent.glob("*.app")) != [app] or not os.access(app / "TaskZen", os.X_OK):
        raise SystemExit("Expected only the Task Zen device app and its executable.")
    info = plistlib.loads((app / "Info.plist").read_bytes())
    expected = {
        "CFBundleIdentifier": BUNDLE,
        "CFBundleDisplayName": "Task Zen",
        "CFBundleExecutable": "TaskZen",
        "CFBundleVersion": build,
        "DTPlatformName": "iphoneos",
        "UIBackgroundModes": ["audio"],
    }
    for field, value in expected.items():
        if info.get(field) != value:
            raise SystemExit(f"Unexpected archive value for {field}.")
    if info.get("ITSAppUsesNonExemptEncryption") is not False:
        raise SystemExit("Verify the export compliance declaration before uploading.")
    if not info.get("NSRemindersFullAccessUsageDescription", "").strip():
        raise SystemExit("Missing Reminders usage description.")
    privacy = plistlib.loads((app / "PrivacyInfo.xcprivacy").read_bytes())
    if privacy.get("NSPrivacyTracking") is not False or privacy.get("NSPrivacyCollectedDataTypes") != []:
        raise SystemExit("Review the privacy disclosures before uploading.")
    for name in ["Assets.car", *MEDIA]:
        if not (app / name).is_file() or not (app / name).stat().st_size:
            raise SystemExit(f"Missing resource {name}.")
    metadata = app / "Metadata.appintents/extract.actionsdata"
    if not metadata.is_file():
        raise SystemExit("Missing App Intents metadata in the iPhone archive.")
    actions = metadata.read_bytes()
    for intent in INTENTS:
        if intent.encode() not in actions:
            raise SystemExit(f"App Intents metadata is missing {intent}.")
    if archive_entitlements(app) != {"com.apple.developer.applesignin": ["Default"]}:
        raise SystemExit("Check the archived Sign in with Apple entitlement before distribution.")
    forbidden = {".p8", ".p12", ".key", ".mobileprovision", ".xctest", ".storekit", ".metal", ".md", ".swift"}
    if any(path.suffix.lower() in forbidden for path in app.rglob("*")):
        raise SystemExit("Unexpected test, signing or source files inside the app.")
    return info["CFBundleShortVersionString"]


def authorize_source():
    required = {
        "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_REF": BRANCH,
        "GITHUB_ACTOR": "Schaafd",
        "GITHUB_TRIGGERING_ACTOR": "Schaafd",
        "RUNNER_ENVIRONMENT": "github-hosted",
        "GITHUB_JOB": "upload",
    }
    if any(os.environ.get(name) != value for name, value in required.items()):
        raise SystemExit("Unexpected distribution source, actor or runner.")
    if os.environ.get("GITHUB_EVENT_NAME") not in {"push", "workflow_dispatch"}:
        raise SystemExit("Unexpected distribution event.")


def distribute(archive, key_id, issuer, private_key):
    authorize_source()
    if not re.fullmatch(r"[A-Z0-9]{10}", key_id):
        raise SystemExit("Missing or invalid ASC_KEY_ID.")
    try:
        issuer = str(uuid.UUID(issuer))
    except ValueError:
        raise SystemExit("Missing or invalid ASC_ISSUER_ID.") from None
    if not private_key.startswith("-----BEGIN PRIVATE KEY-----") or not private_key.endswith(
        "-----END PRIVATE KEY-----"
    ):
        raise SystemExit("Expected the original App Store Connect .p8 file.")

    # Only this one destination is supported. No caller-supplied export options.
    options = {
        "method": "app-store-connect",
        "teamID": "GBJSTNV436",
        "signingStyle": "automatic",
        "destination": "upload",
        "testFlightInternalTestingOnly": True,
        "manageAppVersionAndBuildNumber": True,
        "uploadSymbols": True,
    }
    with tempfile.TemporaryDirectory(dir=archive.parent) as scratch:
        key = Path(scratch) / f"AuthKey_{key_id}.p8"
        key.touch(mode=0o600)
        key.write_text(private_key + "\n")
        export = Path(scratch) / "ExportOptions.plist"
        export.write_bytes(plistlib.dumps(options))
        valid = subprocess.run(
            ["/usr/bin/openssl", "ec", "-in", str(key), "-pubout", "-passin", "pass:"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if valid.returncode:
            raise SystemExit("Invalid App Store Connect signing key.")
        subprocess.run(
            [
                "xcodebuild",
                "-exportArchive",
                "-archivePath",
                str(archive),
                "-exportPath",
                str(Path(scratch) / "Distribution"),
                "-exportOptionsPlist",
                str(export),
                "-allowProvisioningUpdates",
                "-authenticationKeyPath",
                str(key),
                "-authenticationKeyID",
                key_id,
                "-authenticationKeyIssuerID",
                issuer,
            ],
            check=True,
        )


def run(upload):
    # Do not pass secret values to any child process in the environment.
    private_key = os.environ.pop("ASC_PRIVATE_KEY", "").strip()
    key_id = os.environ.pop("ASC_KEY_ID", "").strip()
    issuer = os.environ.pop("ASC_ISSUER_ID", "").strip()
    archive = Path(os.environ["RUNNER_TEMP"]) / "TaskZen.xcarchive"
    build = os.environ["GITHUB_RUN_NUMBER"] + "." + os.environ["GITHUB_RUN_ATTEMPT"]
    version = check_archive(archive, build)
    message = f"Verified the Task Zen {version} ({build}) iPhone archive for {os.environ['GITHUB_SHA']}."
    if upload:
        distribute(archive, key_id, issuer, private_key)
        message = (
            "Uploaded to internal TestFlight. Check processing in "
            "[App Store Connect](https://appstoreconnect.apple.com/apps)."
        )
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        print(message, file=summary)
    return message


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--upload", action="store_true")
    print(run(parser.parse_args().upload))
