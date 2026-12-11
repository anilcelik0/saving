#!/bin/sh
# build-app aab|apk BUILD_NUMBER  (inside the image; see build.ps1)
set -eu
TARGET="$1"; BUILD="$2"
FLUTTER_VERSION=3.50.1
H=/root

# First run: Flutter from git, JDK + Android SDK copied from Saving's build volume (read-only at /flet).
if [ ! -x "$H/flutter/$FLUTTER_VERSION/bin/flutter" ]; then
    mkdir -p "$H/flutter"
    git clone --depth 1 -b "$FLUTTER_VERSION" https://github.com/flutter/flutter.git "$H/flutter/$FLUTTER_VERSION"
fi
if [ ! -d "$H/Android/sdk" ]; then mkdir -p "$H/Android" && cp -a /flet/Android/sdk "$H/Android/sdk"; fi
if [ ! -d "$H/java" ]; then cp -a /flet/java "$H/java"; fi

export JAVA_HOME="$(ls -d "$H"/java/*/ | head -1)"
export ANDROID_HOME="$H/Android/sdk" ANDROID_SDK_ROOT="$H/Android/sdk"
export PATH="$H/flutter/$FLUTTER_VERSION/bin:$JAVA_HOME/bin:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
export FLUTTER_SUPPRESS_ANALYTICS=true PUB_CACHE="$H/.pub-cache"
SDKMANAGER="$(ls -d "$ANDROID_HOME"/cmdline-tools/*/bin/sdkmanager | head -1)"
yes | "$SDKMANAGER" --licenses > /dev/null 2>&1 || true

# A clean copy of the sources (the mount is read-only; Windows build outputs and local paths stay out).
mkdir -p /work/app
rsync -a --delete --exclude build/ --exclude .dart_tool/ --exclude android/local.properties \
    --exclude android/key.properties --exclude android/.gradle/ /src/ /work/app/
cd /work/app

DEFINES=""
if [ -f /keys/key.properties ]; then
    sed 's#^storeFile=.*#storeFile=/keys/upload-keystore.jks#' /keys/key.properties > android/key.properties
fi
if [ -f /keys/defines.json ]; then DEFINES="--dart-define-from-file=/keys/defines.json"; fi

flutter --version | head -1
flutter pub get
if [ "$TARGET" = "aab" ]; then
    [ -f android/key.properties ] || { echo "upload key missing"; exit 1; }
    flutter build appbundle --release --build-number "$BUILD" $DEFINES
    OUT=build/app/outputs/bundle/release/app-release.aab
else
    flutter build apk --release --build-number "$BUILD" $DEFINES
    OUT=build/app/outputs/flutter-apk/app-release.apk
fi
NAME="lineup-$(grep '^version:' pubspec.yaml | sed 's/version: *//; s/+.*//')+$BUILD.${TARGET}"
cp "$OUT" "/out/$NAME"
echo "built /out/$NAME"
