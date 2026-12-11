# Build the Line Up Android app in Docker (Linux), output in mobile_lineup/dist/.
#   .\packaging\build.ps1 aab 1      # Play Store bundle, signed with the upload key in ~\keys\lineup
#   .\packaging\build.ps1 apk 1      # release APK (same key) for a quick install
# Every Play upload needs a higher build number. ~\keys\lineup holds upload-keystore.jks + key.properties (never in
# the repo) and an optional defines.json (--dart-define-from-file: GOOGLE_SERVER_CLIENT_ID, REVENUECAT_API_KEY,
# ADMOB_REWARDED_UNIT; 9.1). The first run copies the JDK + Android SDK from Saving's build volume and downloads
# Flutter (several GB).
param([ValidateSet("apk", "aab")][string]$Target = "aab", [int]$BuildNumber = 1)
$ErrorActionPreference = "Continue"  # Docker writes progress to stderr; exit codes are checked instead
$app = Split-Path $PSScriptRoot -Parent
$keys = if ($env:LINEUP_KEYSTORE_DIR) { $env:LINEUP_KEYSTORE_DIR } else { Join-Path $HOME "keys\lineup" }
if (-not (Test-Path (Join-Path $keys "upload-keystore.jks"))) { Write-Error "Upload key not found in $keys"; exit 1 }
New-Item -ItemType Directory -Force (Join-Path $app "dist") | Out-Null

docker build -t lineup-build "$PSScriptRoot"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
# capped: the same Docker VM runs the live server
docker run --rm --memory 5g --memory-swap 5g -v "${app}:/src:ro" -v "${app}\dist:/out" -v "${keys}:/keys:ro" `
    -v lineup-build-home:/root -v lineup-build-work:/work -v flet-build-home:/flet:ro `
    lineup-build $Target $BuildNumber
exit $LASTEXITCODE
