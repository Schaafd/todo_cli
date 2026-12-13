#!/bin/bash
set -euo pipefail

archive="${RUNNER_TEMP:?}/TaskZen.xcarchive"
build="${GITHUB_RUN_NUMBER:?}.${GITHUB_RUN_ATTEMPT:?}"
xcodebuild -version
bash ios/TaskZenTools/metal.sh
xcodebuild -help > "$RUNNER_TEMP/xcode-help.txt" 2>&1
grep -Fq testFlightInternalTestingOnly "$RUNNER_TEMP/xcode-help.txt" || {
  echo "::error::This Xcode does not advertise internal-only distribution."
  exit 1
}
xcodebuild -quiet archive -project ios/TaskZen.xcodeproj -scheme TaskZen \
  -destination 'generic/platform=iOS' -configuration Release \
  -derivedDataPath "$RUNNER_TEMP/DerivedData" -archivePath "$archive" \
  CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO CURRENT_PROJECT_VERSION="$build"

# Export uses the archived signature to discover capabilities. Carry only
# the requested Sign in with Apple entitlement across the unsigned build.
# This local signature uses no key. Xcode replaces it during cloud signing.
/usr/bin/codesign --force --sign - --timestamp=none --generate-entitlement-der \
  --entitlements ios/TaskZen/TaskZen.entitlements "$archive/Products/Applications/TaskZen.app"
python3 -I ios/TestFlight/release.py --verify
