#!/usr/bin/env bash
# Runs integration_test/app_flow_test.dart on the connected phone against the backend behind adb reverse
# (device 127.0.0.1:8000 -> PC :80, i.e. the live server). MIUI blocks `adb install` and injected taps, so the test
# APK is installed from inside the device (pm install) and the test drives the app itself. Screenshots are taken
# whenever the test logs `LUTEST SHOT <name>`; the LUTEST log lines go to $OUT/flow.log.
# Usage: [TEST=integration_test/<flow>_test.dart] [DEFINES="--dart-define=ONLY=catalog"] bash tool/device_flow.sh [OUT_DIR]   (needs Flutter 3.50.1 at ~/flutter/3.50.1, Android SDK at ~/Android/sdk)
set -u
export MSYS_NO_PATHCONV=1
ROOT="$(cd "$(dirname "$0")/.." && pwd -W)"
OUT="${1:-$ROOT/build/device_flow}"
ADB="$HOME/Android/sdk/platform-tools/adb.exe"
FLUTTER="$HOME/flutter/3.50.1/bin/flutter.bat"
PKG=tr.com.appmanager.lineup
TEST="${TEST:-integration_test/app_flow_test.dart}"
mkdir -p "$OUT"
rm -f "$OUT"/*.png "$OUT/flow.log"

cd "$ROOT" || exit 1
export ANDROID_HOME="$(cygpath -w "$HOME/Android/sdk")" FLUTTER_SUPPRESS_ANALYTICS=true  # Gradle needs a Windows path
"$FLUTTER" build apk --debug -t "$TEST" \
  --dart-define=API_URL=http://127.0.0.1:8000/api/v1 ${DEFINES:-} > "$OUT/build.log" 2>&1
grep -q "Built " "$OUT/build.log" || { tail -20 "$OUT/build.log"; exit 1; }

"$ADB" push "$ROOT/build/app/outputs/flutter-apk/app-debug.apk" /data/local/tmp/lineup-flow.apk >/dev/null 2>&1
"$ADB" shell pm install -r /data/local/tmp/lineup-flow.apk
"$ADB" shell rm -f /data/local/tmp/lineup-flow.apk
"$ADB" reverse tcp:8000 tcp:80 >/dev/null
"$ADB" logcat -c
"$ADB" shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1

while IFS= read -r line; do
  line="${line%$'\r'}"   # (no `tr` in the pipe: it buffers, the screenshots would come too late)
  case "$line" in
    *"LUTEST SHOT "*)
      "$ADB" exec-out screencap -p > "$OUT/${line##*LUTEST SHOT }.png"
      echo "$line" >> "$OUT/flow.log" ;;
    *"LUTEST DONE"*) echo "$line" | tee -a "$OUT/flow.log"; break ;;   # the test's last line
    *"LUTEST "*) echo "$line" | tee -a "$OUT/flow.log" ;;
  esac
done < <(timeout 3600 "$ADB" logcat -v raw -s flutter)
kill "$!" 2>/dev/null   # stop logcat (timeout passes the signal on); a pipe would keep it waiting for its next line
echo "screens + log: $OUT"
