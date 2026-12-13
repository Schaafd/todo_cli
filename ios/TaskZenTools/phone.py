"""Choose one installed iPhone simulator, preferring the selected SDK."""

import json
import re
import sys

sdk = tuple(map(int, sys.argv[1].split(".")[:2]))
name = sys.argv[2] if len(sys.argv) > 2 else None
storekit_tests = "--storekit-tests" in sys.argv[3:]
candidates = []
for runtime, devices in json.load(sys.stdin)["devices"].items():
    match = re.search(r"\biOS-(\d+)-(\d+)", runtime)
    if not match:
        continue
    version = tuple(map(int, match.groups()))
    for device in devices:
        if not device.get("isAvailable", True) or version < (17, 0):
            continue
        if not device["name"].startswith("iPhone"):
            continue
        if name and name not in (device["name"], device["udid"]):
            continue
        # FB22237318: the iOS 26.3–26.5 simulator can reject local StoreKit
        # configurations in CLI tests. Prefer a compatible installed runtime.
        # Keep the normal developer launch behavior (including chosen UDID).
        compatible = not storekit_tests or not (26, 3) <= version <= (26, 5)
        score = (
            compatible,
            device["state"] == "Booted",
            version == sdk,
            version,
            device["name"] == "iPhone 17",
            device["name"],
        )
        candidates.append((score, device["udid"]))

if not candidates:
    sys.exit("No matching iPhone simulator. Check xcrun simctl list devices available.")
print(max(candidates)[1])
