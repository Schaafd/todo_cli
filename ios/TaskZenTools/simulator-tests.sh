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
fold=TaskZenUITests/FlowTests/testDuoCarriesSelectionAndDraftAcrossDisplays
case "$phone/$ZEN_SUITE" in
    "iPhone 17/phone"|"iPhone Duo/duo"|"iPhone Duo/duo-hosted"|"iPhone Duo/duo-editor"|"iPhone Duo/duo-lists") ;;
    *) echo "Unknown device or test group" >&2; exit 2 ;;
esac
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
    local runner="com.schaafd.TaskZenUITests.xctrunner" home="" marker request
    local runnerPlist="$(dirname "$product")/TaskZenUITests-Runner.app/Info.plist"
    if [[ -f "$runnerPlist" ]]; then runner="$(plutil -extract CFBundleIdentifier raw "$runnerPlist")"; fi
    echo "Waiting for $runner to request simulator poses"
    for request in 180 Calm Terminal 90 0; do
        while true; do
            if [[ -e "$RUNNER_TEMP/zen-tests-ended" ]]; then return; fi
            if [[ -z "$home" || ! -d "$home" ]]; then
                home="$(xcrun simctl get_app_container "$id" "$runner" data 2>/dev/null || true)"
                if [[ -z "$home" ]]; then sleep 4; continue; fi
            fi
            marker="$home/Documents/zen-pose-$request"
            if [[ -n "$home" && -f "$marker" ]]; then break; fi
            sleep 1
        done
        case "$request" in
            Calm|Terminal)
                # XCTest on 27.1 otherwise captures the inactive outer panel.
                sleep 1
                stable_frame "$marker.png" --display=3
                ;;
            *) pose "$request" ;;
        esac
        touch "$marker.done"
    done
}

# Compare the center of consecutive frames. On a cold launch the system
# status bar can be visible for several seconds before the app draws a row.
stable_frame() {
    local output="$1" i ready=0
    shift
    local sample="$RUNNER_TEMP/zen-frame.bmp" previous="$RUNNER_TEMP/zen-previous.bmp"
    local thumb="$RUNNER_TEMP/zen-frame.png"
    for ((i=1; i<=14; i++)); do
        xcrun simctl io "$id" screenshot "$@" "$output"
        sips -z 96 96 "$output" --out "$thumb" >/dev/null
        sips -c 64 64 -s format bmp "$thumb" --out "$sample" >/dev/null
        if ! has_content "$sample"; then
            ready=0
        elif ((ready)) && cmp -s "$sample" "$previous"; then
            return 0
        else
            ready=1
            mv "$sample" "$previous"
        fi
        sleep 1
    done
    echo "No stable app content on $phone for $(basename "$output")." >&2
    return 1
}

# The launch color and inactive displays have only a handful of distinct
# channel values. A cropped app frame includes text, icons or scenery.
has_content() {
    python3 - "$1" <<'PY'
from pathlib import Path
import sys

bmp = Path(sys.argv[1]).read_bytes()
start = int.from_bytes(bmp[10:14], 'little')
sys.exit(0 if bmp[:2] == b"BM" and len(set(bmp[start:])) >= 16 else 1)
PY
}

capture() {
    local name="$1"
    shift
    xcrun simctl launch --terminate-running-process "$id" "$bundle" --zen-sample "$@"
    local output="$RUNNER_TEMP/previews/$phone-$name.png"
    sleep 5
    if [[ "$phone" != "iPhone Duo" ]]; then
        stable_frame "$output"
    elif [[ "$name" == Inner-* ]]; then
        stable_frame "$output" --display=3
    else
        stable_frame "$output" --display=1
    fi
}

restart_duo() {
    # Release the test display surfaces before capturing the sample scenes.
    [[ "$phone" == "iPhone Duo" && -n "$id" ]]
    xcrun simctl shutdown "$id"
    xcrun simctl bootstatus "$id" -b
    local data
    data="$(xcrun simctl get_app_container "$id" "$bundle" data)"
    test -f "$data/Documents/task-zen-ci"
}

run_tests() {
    local name="$1"
    shift
    local results="$RUNNER_TEMP/$name.xcresult"
    if ! xcodebuild -project TaskZen.xcodeproj -scheme TaskZen -configuration Debug \
        -destination "platform=iOS Simulator,id=$id" -derivedDataPath "$RUNNER_TEMP/zen-build" \
        -parallel-testing-enabled NO -test-timeouts-enabled YES -default-test-execution-time-allowance 360 \
        -maximum-test-execution-time-allowance 600 -resultBundlePath "$results" "$@" test-without-building; then
        # --only-failures omits screenshots taken immediately before XCTFail.
        mkdir -p "$RUNNER_TEMP/failures"
        xcrun xcresulttool export attachments --path "$results" --output-path "$RUNNER_TEMP/failures/$name" || true
        return 1
    fi
}

case "$1" in
    boot)
        sdk="$(xcrun --sdk iphonesimulator --show-sdk-version)"
        id="$(xcrun simctl list devices available -j | python3 TaskZenTools/phone.py "$sdk" "$phone" --storekit-tests)"
        echo "Booting $phone ($id)"
        echo "SIM_ID=$id" >>"$GITHUB_ENV"
        xcrun simctl help ui || true
        xcrun simctl bootstatus "$id" -b
        ;;
    install)
        echo "Installing Task Zen"
        xcrun simctl install "$id" "$product"
        if [[ "$ZEN_SUITE" == phone || "$ZEN_SUITE" == duo-hosted ]]; then
            echo "Granting the test app access to the simulator's Reminders"
            xcrun simctl privacy "$id" grant reminders "$bundle"
        fi
        data="$(xcrun simctl get_app_container "$id" "$bundle" data)"
        mkdir -p "$data/Documents"
        touch "$data/Documents/task-zen-ci"
        ;;
    restart)
        restart_duo
        ;;
    preview)
        mkdir -p "$RUNNER_TEMP/previews"
        if [[ "$phone" == "iPhone Duo" ]]; then
            [[ -x "$helper" ]] || build_hinge
            pose 0
        fi
        capture Calm
        capture Terminal --zen-terminal
        capture Projects --zen-projects
        capture LargerText -UIPreferredContentSizeCategoryName UICTContentSizeCategoryAccessibilityXL
        capture Terminal-LargerText --zen-terminal -UIPreferredContentSizeCategoryName UICTContentSizeCategoryAccessibilityXL
        if [[ "$phone" == "iPhone 17" ]]; then
            capture Grove --zen-scene=Grove
            capture Dune --zen-scene=Dune
            capture Tide --zen-scene=Tide
            capture Board --zen-board --zen-scene=Terraces
            capture Egret --zen-scene=Egret
            capture Waves --zen-scene=wave
            capture Portal --zen-transition
            capture Vortex --zen-transition --zen-vortex
            capture Drop --zen-transition --zen-ripple --zen-fall
            capture Impact --zen-transition --zen-ripple --zen-impact
            capture Ripple --zen-transition --zen-ripple
            capture Wave --zen-transition --zen-ripple --zen-switch
            capture After --zen-transition --zen-ripple --zen-switch --zen-after
            capture Arrived --zen-transition --zen-ripple --zen-switch --zen-after --zen-arrived
            capture AllOpen --zen-open
            capture Terminal-Open --zen-terminal --zen-open
            capture Terminal-ToOpen --zen-terminal --zen-transition --zen-ripple --zen-fall
            capture Terminal-ToToday --zen-terminal --zen-open --zen-transition --zen-ripple --zen-fall
        else
            pose 180
            capture Inner-Calm
            capture Inner-Terminal --zen-terminal
            capture Inner-Projects --zen-projects
            capture Inner-Aurora --zen-scene=Aurora
            capture Inner-Ripple --zen-transition --zen-ripple
            capture Inner-Wave --zen-transition --zen-ripple --zen-switch
            capture Inner-After --zen-transition --zen-ripple --zen-switch --zen-after
            capture Inner-Arrived --zen-transition --zen-ripple --zen-switch --zen-after --zen-arrived
            capture Inner-AllOpen --zen-open
            capture Inner-Board --zen-board --zen-scene=Terraces
            pose 0
        fi
        xcrun simctl terminate "$id" "$bundle"
        xcrun swift TaskZenTools/verify-previews.swift "$RUNNER_TEMP/previews/"*.png
        ;;
    test)
        # One clean job per Duo group. Keep unclassified UI tests in the
        # editor group automatically. No test is retried or skipped on error.
        if [[ "$phone" == "iPhone Duo" && "$ZEN_SUITE" != duo-hosted ]]; then
            build_hinge
            pose 0
        fi
        case "$ZEN_SUITE" in
            phone)
                run_tests Zen
                ;;
            duo-hosted)
                run_tests Zen -only-testing:TaskZenTests
                ;;
            duo)
                watch_poses &
                watcher=$!
                trap 'touch "$RUNNER_TEMP/zen-tests-ended"; wait "$watcher" || true' EXIT
                run_tests Zen "-only-testing:$fold"
                ;;
            duo-editor|duo-lists)
                lists=()
                editor=(-skip-testing:TaskZenTests "-skip-testing:$fold")
                for test in testLargeTextCanReachBothModes testOfflineMixerAndSoloPlaybackOnFreePlan \
                    testOnlyChosenSongsAppearInFocusAndSoundscapes testPreviewAndReplayPortalOnTheFreePlan \
                    testPreviewDuplicateBeforeImportingAndUndo testTerminalGripChangesOrder \
                    testTodayCanKeepAndReopenACompletion testVisitProjectAndExecuteCommand; do
                    lists+=("-only-testing:TaskZenUITests/FlowTests/$test")
                    editor+=("-skip-testing:TaskZenUITests/FlowTests/$test")
                done
                if [[ "$ZEN_SUITE" == "duo-lists" ]]; then
                    run_tests Zen "${lists[@]}"
                else
                    run_tests Zen "${editor[@]}"
                fi
                ;;
            *) exit 2 ;;
        esac
        ;;
    layouts)
        views="$RUNNER_TEMP/layouts"
        xcrun xcresulttool export attachments --path "$RUNNER_TEMP/Zen.xcresult" --output-path "$views"
        require_screens() {
            local name
            for name in "$@"; do
                grep -qF "$name" "$views/manifest.json" || {
                    echo "Missing $name screenshot in $ZEN_SUITE" >&2
                    return 1
                }
            done
        }
        if [[ "$ZEN_SUITE" == phone || "$ZEN_SUITE" == duo-editor ]]; then
            require_screens TaskZen-Reminder TaskZen-Plus TaskZen-Batch TaskZen-Focus
        fi
        if [[ "$ZEN_SUITE" == phone || "$ZEN_SUITE" == duo-lists ]]; then
            require_screens TaskZen-MySongs TaskZen-Soundscapes TaskZen-Import TaskZen-Export TaskZen-CompletedToday
        fi
        if [[ "$ZEN_SUITE" == phone || "$ZEN_SUITE" == duo-hosted ]]; then
            for mode in Calm Terminal; do
                for size in Compact Wide Portrait LargerText LargestText Narrow Board-LargestText; do
                    require_screens "$mode-$size"
                done
            done
        fi
        if [[ "$ZEN_SUITE" == duo ]]; then
            require_screens Duo-Open-Calm Duo-Open-Terminal
        fi
        ;;
    *) exit 2 ;;
esac
