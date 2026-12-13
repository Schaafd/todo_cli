#!/usr/bin/env bash
# Build and run on an installed iPhone simulator. No signing team needed.
set -euo pipefail
cd "$(dirname "$0")/.."

case "${1:-}" in
    --help|-h)
        printf '%s\n' 'run.sh ["iPhone Duo" | simulator-UDID] [--sample] [--terminal]' \
            'With no device name, use the booted iPhone or an installed iPhone matching the active SDK.' \
            'Sample tasks are held in memory. --terminal also enables --sample.'
        exit 0 ;;
esac
name=""
args=()
for option in "$@"; do
    case "$option" in
        --sample) args+=(--zen-sample) ;;
        --terminal) args+=(--zen-sample --zen-terminal) ;;
        -*) echo "Unknown argument $option. See --help." >&2; exit 2 ;;
        *) name="$option" ;;
    esac
done
if ! xcrun --find simctl >/dev/null 2>&1 || ! xcrun --sdk iphonesimulator --show-sdk-path >/dev/null 2>&1; then
    echo "Open Xcode, install an iOS simulator runtime in Settings → Components and select Xcode in Settings → Locations → Command Line Tools." >&2
    exit 1
fi
sdk="$(xcrun --sdk iphonesimulator --show-sdk-version)"
id="$(xcrun simctl list devices available -j | xcrun python3 TaskZenTools/phone.py "$sdk" "$name")"
derived="$HOME/Library/Developer/Xcode/DerivedData/TaskZen-Simulator"
bash TaskZenTools/metal.sh
echo "Building Task Zen for $id"
xcrun simctl bootstatus "$id" -b
xcodebuild -quiet -scheme TaskZen -project TaskZen.xcodeproj -configuration Debug \
    -destination "platform=iOS Simulator,id=$id" -derivedDataPath "$derived" build
xcrun simctl install "$id" "$derived/Build/Products/Debug-iphonesimulator/TaskZen.app"
apps="$(xcode-select -p)/Applications"
if [[ -d "$apps/Device Hub.app" ]]; then
    open "$apps/Device Hub.app"
elif [[ -d "$apps/DeviceHub.app" ]]; then
    open "$apps/DeviceHub.app"
elif [[ -d "$apps/Simulator.app" ]]; then
    open "$apps/Simulator.app" --args -CurrentDeviceUDID "$id"
else
    echo "Open Device Hub from Xcode to view your simulator."
fi
xcrun simctl launch --terminate-running-process "$id" com.schaafd.TaskZen ${args[@]+"${args[@]}"}
