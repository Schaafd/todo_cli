#!/usr/bin/env bash
# An optional, disposable preview for a Mac with the command line tools.
# Its in-memory example data and disabled sync are isolated from the iOS app.
set -euo pipefail
cd "$(dirname "$0")/.."

compile_portal() {
    mkdir -p "$1"
    xcrun --sdk macosx metal -std=metal3.1 -o "$1/default.metallib" TaskZen/UI/Portal.metal
}

if [[ "${1:-}" == --shaders-only ]]; then
    compile_portal "$2"
    shasum -a 256 TaskZen/UI/Portal.metal | cut -d' ' -f1 > "$2/source.sha256"
    exit 0
fi
dest="../dist/TaskZen"
mkdir -p "$dest"
dest="$(cd "$dest" && pwd -P)"
app="$dest/Task Zen Preview.app"
sdk="$(xcrun --sdk macosx --show-sdk-path)"
# The standalone 27.0 tools may lack the SwiftUI macro plug-in. Prefer the
# compatible SDK when both are installed. Xcode ships its own plug-ins.
compat="$(dirname "$sdk")/MacOSX26.5.sdk"
if [[ -d "$compat" ]]; then sdk="$compat"; fi
support="$sdk/System/iOSSupport"
[[ -d "$support" ]] || { echo "Install recent Xcode Command Line Tools to get Mac Catalyst support." >&2; exit 1; }
[[ ! -L "$app" ]] || { echo "Choose a local build folder." >&2; exit 1; }
exec_dir="$app/Contents/MacOS"
resources="$app/Contents/Resources"
mkdir -p "$exec_dir" "$resources"
# Use stable input timestamps when the checkout is in a cloud-backed folder.
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp TaskZen/Core/*.swift TaskZen/Apple/*.swift TaskZen/UI/*.swift "$work/"
xcrun swiftc -target "$(uname -m)-apple-ios17.0-macabi" -sdk "$sdk" \
    -Fsystem "$support/System/Library/Frameworks" -I "$support/usr/include" -L "$support/usr/lib" \
    -D ZEN_PREVIEW -swift-version 5 -O -whole-module-optimization -parse-as-library \
    "$work"/*.swift -o "$exec_dir/Preview"
cp TaskZen/Media/* "$resources/"
if [[ -n "${TASKZEN_PREVIEW_METAL:-}" ]]; then
    # Command Line Tools alone can use the artifact from the matching build.
    digest="$(shasum -a 256 TaskZen/UI/Portal.metal | cut -d' ' -f1)"
    [[ "$digest" == "$(cat "$TASKZEN_PREVIEW_METAL/source.sha256")" ]] || {
        echo 'The Mac shader was compiled from another version of Portal.metal.' >&2
        exit 1
    }
    cp "$TASKZEN_PREVIEW_METAL/default.metallib" "$resources/"
elif xcrun --sdk macosx metal --version >/dev/null 2>&1; then
    compile_portal "$resources"
else
    # Clear an older compiled effect when rebuilding with just the CLT.
    rm -f "$resources/default.metallib"
    echo "Metal compiler unavailable. The Mac preview will use soft fades."
fi
cat > "$app/Contents/Info.plist" <<'INFO'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleIdentifier</key><string>com.schaafd.TaskZen.localpreview</string>
    <key>CFBundleName</key><string>Task Zen Preview</string>
    <key>CFBundleDisplayName</key><string>Task Zen Preview</string>
    <key>CFBundleIconFile</key><string>Preview.icns</string>
    <key>CFBundlePackageType</key><string>APPL</string>
    <key>CFBundleExecutable</key><string>Preview</string>
    <key>CFBundleShortVersionString</key><string>1.4</string>
    <key>CFBundleVersion</key><string>1</string>
    <key>UIUserInterfaceStyle</key><string>Dark</string>
    <key>UIApplicationSceneManifest</key>
    <dict><key>UIApplicationSupportsMultipleScenes</key><false/></dict>
</dict>
</plist>
INFO
icon="$work/Preview.iconset"
mkdir "$icon"
for size in 16 32 128 256 512; do
    for scale in 1 2; do
        suffix=""
        if [[ "$scale" == 2 ]]; then suffix="@2x"; fi
        sips -Z "$((size * scale))" TaskZen/Assets.xcassets/AppIcon.appiconset/Zen.png \
            --out "$icon/icon_${size}x${size}$suffix.png" >/dev/null
    done
done
iconutil --convert icns "$icon" --output "$resources/Preview.icns"
codesign --force --sign - "$app"
codesign --verify --strict "$app"
echo "Built $app"
if [[ "${1:-}" != --build-only ]]; then open "$app"; fi
