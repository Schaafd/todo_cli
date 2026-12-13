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

# The hosted runtime predates XCUIHinge. Build only the reviewed MIT
# simulator helper. Neither the helper nor its frameworks enter Task Zen.
helper="$RUNNER_TEMP/zen-hinge"
build_hinge() {
    local revision=06cb720276281da7f1aadd3874acb0d0ae5eb2b5
    local digest=623d9ddc8e0668de344cc243455277e89ef20ae526dd55e8eefa677f6ed10fb3
    curl --fail --silent --show-error --retry 3 --max-time 30 \
        "https://raw.githubusercontent.com/artemnovichkov/hinge/$revision/skills/hinge/scripts/hinge_helper.m" \
        -o "$helper.m"
    printf '%s  %s\n' "$digest" "$helper.m" | shasum -a 256 -c -
    xcrun --sdk iphonesimulator clang -arch arm64 -mios-simulator-version-min=17.0 -O2 -fobjc-arc \
        -o "$helper" "$helper.m" -framework Foundation -framework CoreFoundation -framework IOKit -framework CoreMotion
    codesign --force --sign - "$helper"
}

pose() {
    echo "Setting Duo simulator hinge to $1 degrees"
    xcrun simctl spawn "$id" "$helper" set "$1"
    sleep 2
    local angle
    angle="$(xcrun simctl spawn "$id" "$helper" get)"
    echo "Active angle $angle"
    # Midway readings vary slightly by runtime. Verify the requested posture.
    awk -v measured="$angle" -v target="$1" 'BEGIN { exit !(measured != "" && (measured - target)^2 < 100) }'
}

watch_poses() {
    local runner="com.schaafd.TaskZenUITests.xctrunner" home="" marker degrees
    local runnerPlist="$(dirname "$product")/TaskZenUITests-Runner.app/Info.plist"
    if [[ -f "$runnerPlist" ]]; then runner="$(plutil -extract CFBundleIdentifier raw "$runnerPlist")"; fi
    echo "Waiting for $runner to request simulator poses"
    for degrees in 180 90 0; do
        while true; do
            if [[ -e "$RUNNER_TEMP/zen-tests-ended" ]]; then return; fi
            if [[ -z "$home" || ! -d "$home" ]]; then
                home="$(xcrun simctl get_app_container "$id" "$runner" data 2>/dev/null || true)"
            fi
            marker="$home/Documents/zen-pose-$degrees"
            if [[ -n "$home" && -f "$marker" ]]; then break; fi
            sleep 1
        done
        pose "$degrees"
        touch "$marker.done"
    done
}

capture() {
    local name="$1"
    shift
    xcrun simctl launch --terminate-running-process "$id" "$bundle" --zen-sample "$@"
    sleep 3
    local output="$RUNNER_TEMP/previews/$phone-$name.png"
    if [[ "$phone" != "iPhone Duo" ]]; then
        xcrun simctl io "$id" screenshot "$output"
    elif [[ "$name" == Inner-* ]]; then
        xcrun simctl io "$id" screenshot --display=3 "$output"
    else
        xcrun simctl io "$id" screenshot --display=1 "$output"
    fi
}

case "$1" in
    boot)
        sdk="$(xcrun --sdk iphonesimulator --show-sdk-version)"
        id="$(xcrun simctl list devices available -j | python3 TaskZenTools/phone.py "$sdk" "$phone")"
        echo "Booting $phone ($id)"
        echo "SIM_ID=$id" >>"$GITHUB_ENV"
        xcrun simctl help ui || true
        xcrun simctl bootstatus "$id" -b
        ;;
    install)
        echo "Installing Task Zen"
        xcrun simctl install "$id" "$product"
        echo "Granting the test app access to the simulator's Reminders"
        xcrun simctl privacy "$id" grant reminders "$bundle" || xcrun simctl help privacy
        data="$(xcrun simctl get_app_container "$id" "$bundle" data)"
        mkdir -p "$data/Documents"
        touch "$data/Documents/task-zen-ci"
        ;;
    preview)
        mkdir -p "$RUNNER_TEMP/previews"
        if [[ "$phone" == "iPhone Duo" ]]; then
            build_hinge
            pose 0
        fi
        capture Calm
        capture Terminal --zen-terminal
        capture Projects --zen-projects
        if [[ "$phone" == "iPhone 17" ]]; then
            capture Grove --zen-scene=Grove
            capture Dune --zen-scene=Dune
            capture Tide --zen-scene=Tide
        else
            pose 180
            capture Inner-Calm
            capture Inner-Terminal --zen-terminal
            capture Inner-Projects --zen-projects
            pose 0
        fi
        xcrun simctl terminate "$id" "$bundle"
        ;;
    test)
        results="$RUNNER_TEMP/Zen.xcresult"
        if [[ "$phone" == "iPhone Duo" ]]; then
            [[ -x "$helper" ]] || build_hinge
            pose 0
            watch_poses &
            watcher=$!
            trap 'touch "$RUNNER_TEMP/zen-tests-ended"; wait "$watcher" || true' EXIT
        fi
        if ! xcodebuild -project TaskZen.xcodeproj -scheme TaskZen -configuration Debug \
            -destination "platform=iOS Simulator,id=$id" -derivedDataPath "$RUNNER_TEMP/zen-build" \
            -parallel-testing-enabled NO -test-timeouts-enabled YES -default-test-execution-time-allowance 240 \
            -maximum-test-execution-time-allowance 300 -resultBundlePath "$results" test-without-building; then
            xcrun xcresulttool export attachments --path "$results" --output-path "$RUNNER_TEMP/failures" \
                --only-failures || true
            exit 1
        fi
        ;;
    layouts)
        xcrun xcresulttool export attachments --path "$RUNNER_TEMP/Zen.xcresult" \
            --output-path "$RUNNER_TEMP/layouts"
        # Require the real display transition test in addition to the hosted layouts.
        grep -q 'Duo-Open-Calm' "$RUNNER_TEMP/layouts/manifest.json"
        grep -q 'Duo-Open-Terminal' "$RUNNER_TEMP/layouts/manifest.json"
        ;;
    *) exit 2 ;;
esac
