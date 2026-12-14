#!/bin/sh
# Run from a checkout with the CLI's locked Python dependencies available.
set -eu
if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--stress" ]; }; then
    echo "Usage: check-core.sh [--stress]" >&2
    exit 2
fi
cd "$(dirname "$0")/.."
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT HUP INT TERM
# Copy sources so changes in a cloud-synced checkout cannot interrupt the compiler.
cp TaskZen/Core/*.swift TaskZenChecks/ZenCheck.swift TaskZenChecks/TransferChecks.swift "$work"
xcrun swiftc -swift-version 5 -warnings-as-errors "$work"/*.swift -o "$work/checks"
export PYTHONPATH="$PWD/../src"
python3 TaskZenChecks/roundtrip.py seed "$work/cases"
cp TaskZenChecks/Legacy-1.0.json TaskZenChecks/SharedPhrases.json "$work/cases/"
"$work/checks" "$work/cases"
python3 TaskZenChecks/roundtrip.py check "$work/cases"
python3 TaskZenChecks/profile.py "$work/checks"
xcrun swiftc -swift-version 5 -warnings-as-errors TodoCLI/Models/Task.swift \
    TodoCLI/Persistence/CachedTask.swift TodoCLI/Persistence/CoreDataStack.swift \
    TaskZenChecks/LegacyClient.swift -o "$work/legacy"
for zone in America/Chicago America/Los_Angeles Europe/London Asia/Kolkata Pacific/Auckland UTC; do
    TZ="$zone" "$work/legacy"
done
if [ "${1:-}" = "--stress" ]; then
    mkdir "$work/stress"
    cp TaskZen/Core/*.swift TaskZenChecks/SyncStress.swift "$work/stress/"
    xcrun swiftc -swift-version 5 -O -whole-module-optimization -warnings-as-errors "$work/stress/"*.swift -o "$work/soak"
    "$work/soak"
fi
