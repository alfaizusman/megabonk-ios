#!/bin/bash
set -euo pipefail
base="$(cd "$(dirname "$0")" && pwd)"
sdk="$(xcrun --sdk iphoneos --show-sdk-path)"
xcrun --sdk iphoneos clang++ -fobjc-arc -fno-objc-exceptions -fsyntax-only -std=c++17 -target arm64-apple-ios15.0 -isysroot "$sdk" "$base/launcher/IosSkinPicker.mm"
echo IOS_LAUNCHER_IPHONE_SDK_SYNTAX_OK
