#!/usr/bin/env bash
# Newer Xcode installs ship the Metal compiler as a separate component.
set -euo pipefail
if xcrun --sdk iphoneos metal --version >/dev/null 2>&1; then exit 0; fi
if [[ "${GITHUB_ACTIONS:-}" == true ]]; then
    xcodebuild -downloadComponent metalToolchain
    xcrun --sdk iphoneos metal --version
else
    echo 'In Xcode Settings → Components, install Metal Toolchain, or run xcodebuild -downloadComponent metalToolchain.' >&2
    exit 1
fi
