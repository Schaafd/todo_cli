#!/usr/bin/env bash
# The CI-only EventKit check needs a clean host with a local simulator account.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || {
    echo "Run the TaskZen scheme in Xcode. The CI-only EventKit test will be skipped." >&2
    exit 2
}
cd "$(dirname "$0")/.."
product="$RUNNER_TEMP/zen-build/Build/Products/Debug-iphonesimulator/TaskZen.app"
bundle=com.schaafd.TaskZen
phone="$PHONE"
id="${SIM_ID:-}"

capture() {
    local name="$1"
    shift
    xcrun simctl launch --terminate-running-process "$id" "$bundle" --zen-sample "$@"
    sleep 3
    xcrun simctl io "$id" screenshot "$RUNNER_TEMP/previews/$phone-$name.png"
}

case "$1" in
    boot)
        sdk="$(xcrun --sdk iphonesimulator --show-sdk-version)"
        id="$(xcrun simctl list devices available -j | python3 TaskZenTools/phone.py "$sdk" "$phone")"
        echo "Booting $phone ($id)"
        echo "SIM_ID=$id" >>"$GITHUB_ENV"
        xcrun simctl boot "$id"
        xcrun simctl help ui || true
        ;;
    install)
        xcrun simctl bootstatus "$id" -b
        xcrun simctl install "$id" "$product"
        xcrun simctl privacy "$id" grant reminders "$bundle" || xcrun simctl help privacy
        data="$(xcrun simctl get_app_container "$id" "$bundle" data)"
        mkdir -p "$data/Documents"
        touch "$data/Documents/task-zen-ci"
        ;;
    preview)
        mkdir -p "$RUNNER_TEMP/previews"
        capture Calm
        capture Terminal --zen-terminal
        if [[ "$phone" == "iPhone 17" ]]; then
            capture Grove --zen-scene=Grove
            capture Dune --zen-scene=Dune
            capture Tide --zen-scene=Tide
        fi
        xcrun simctl terminate "$id" "$bundle"
        ;;
    test)
        results="$RUNNER_TEMP/Zen.xcresult"
        if ! xcodebuild -project TaskZen.xcodeproj -scheme TaskZen -configuration Debug \
            -destination "platform=iOS Simulator,id=$id" -derivedDataPath "$RUNNER_TEMP/zen-build" \
            -parallel-testing-enabled NO -test-timeouts-enabled YES -default-test-execution-time-allowance 120 \
            -maximum-test-execution-time-allowance 150 -resultBundlePath "$results" test-without-building; then
            xcrun xcresulttool export attachments --path "$results" --output-path "$RUNNER_TEMP/failures" \
                --only-failures || true
            exit 1
        fi
        ;;
    *) exit 2 ;;
esac
