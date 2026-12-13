#!/bin/sh
# Run from a checkout with the CLI's locked Python dependencies available.
set -eu
cd "$(dirname "$0")/.."
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT HUP INT TERM
# Copy sources so changes in a cloud-synced checkout cannot interrupt the compiler.
cp TaskZen/Core/*.swift TaskZenChecks/ZenCheck.swift "$work"
xcrun swiftc -swift-version 5 -warnings-as-errors "$work"/*.swift -o "$work/checks"
export PYTHONPATH="$PWD/../src"
python3 TaskZenChecks/roundtrip.py seed "$work/cases"
"$work/checks" "$work/cases"
python3 TaskZenChecks/roundtrip.py check "$work/cases"
python3 TaskZenChecks/profile.py "$work/checks"
