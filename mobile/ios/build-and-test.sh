#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
xcodebuild -project BrainMouse.xcodeproj -scheme BrainMouse -configuration Debug -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO build
device_id="$(xcrun simctl list devices available -j | python3 -c 'import json,sys; d=json.load(sys.stdin); print(next(x["udid"] for xs in d["devices"].values() for x in xs if x.get("isAvailable") and x["name"].startswith("iPhone")))')"
xcodebuild -project BrainMouse.xcodeproj -scheme BrainMouse -configuration Debug -destination "platform=iOS Simulator,id=$device_id" CODE_SIGNING_ALLOWED=NO test
