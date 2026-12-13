#!/usr/bin/env bash
# This harness needs a clean GitHub-hosted runner. It grants Reminders
# access only to the installed test app on these disposable simulators.
set -euo pipefail
[[ "$GITHUB_ACTIONS" == true && "$RUNNER_ENVIRONMENT" == github-hosted ]] || {
    echo "Run the TaskZen scheme in Xcode on your own Mac. The CI-only EventKit test will be skipped." >&2
    exit 2
}
cd "$(dirname "$0")/.."
phone="$1"
product="$RUNNER_TEMP/zen-build/Build/Products/Debug-iphonesimulator/TaskZen.app"
mkdir -p "$RUNNER_TEMP/previews"
id="$(xcrun simctl list devices available -j | python3 -c '
import json, sys
runtimes = json.load(sys.stdin)["devices"]
def version(runtime):
    return tuple(map(int, runtime.split("iOS-")[-1].split("-")))
for runtime in sorted((key for key in runtimes if ".iOS-" in key), key=version, reverse=True):
    for device in runtimes[runtime]:
        if device["name"] == sys.argv[1] and device["isAvailable"]:
            print(device["udid"])
            sys.exit()
sys.exit("No matching simulator")
' "$phone")"
echo "Testing $phone ($id)"
xcrun simctl bootstatus "$id" -b
trap 'xcrun simctl shutdown "$id" || true' EXIT
bundle=com.schaafd.TaskZen
xcrun simctl install "$id" "$product"
xcrun simctl privacy "$id" grant reminders "$bundle"
data="$(xcrun simctl get_app_container "$id" "$bundle" data)"
mkdir -p "$data/Documents"
touch "$data/Documents/task-zen-ci"
capture() {
    local name="$1"
    shift
    xcrun simctl launch --terminate-running-process "$id" "$bundle" --zen-sample "$@"
    sleep 3
    xcrun simctl io "$id" screenshot "$RUNNER_TEMP/previews/$phone-$name.png"
}
capture Calm
capture Terminal --zen-terminal
if [[ "$phone" == "iPhone 17" ]]; then
    capture Grove --zen-scene=Grove
    capture Dune --zen-scene=Dune
    capture Tide --zen-scene=Tide
fi
xcrun simctl terminate "$id" "$bundle"
results="$RUNNER_TEMP/$phone.xcresult"
if ! xcodebuild -project TaskZen.xcodeproj -scheme TaskZen -configuration Debug \
    -destination "platform=iOS Simulator,id=$id" -derivedDataPath "$RUNNER_TEMP/zen-build" \
    -parallel-testing-enabled NO -resultBundlePath "$results" test-without-building; then
    xcrun xcresulttool export attachments --path "$results" --output-path "$RUNNER_TEMP/previews/$phone-failures" \
        --only-failures || true
    exit 1
fi
