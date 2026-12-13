"""Choose one installed iPhone simulator, preferring the selected SDK."""

import json
import re
import sys

sdk = tuple(map(int, sys.argv[1].split(".")[:2]))
name = sys.argv[2] if len(sys.argv) > 2 else None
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
        score = (device["state"] == "Booted", version == sdk, version,
                 device["name"] == "iPhone 17", device["name"])
        candidates.append((score, device["udid"]))

if not candidates:
    sys.exit("No matching iPhone simulator. Check xcrun simctl list devices available.")
print(max(candidates)[1])
