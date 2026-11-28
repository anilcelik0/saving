# Build the Android app in Docker (Linux), output in mobile/dist/.
#   .\packaging\build.ps1 apk 1            # test APK (debug-signed release build)
#   .\packaging\build.ps1 aab 2            # Play Store bundle, signed with the upload key in ~\keys\butce-defteri
#                                          # (or $env:BD_KEYSTORE_DIR); every Play upload needs a higher build number
# The first run downloads Flutter, the JDK and the Android SDK into Docker volumes (several GB, ~20+ min).
param([ValidateSet("apk", "aab")][string]$Target = "apk", [int]$BuildNumber = 1)
# Docker writes progress to stderr; Windows PowerShell would treat that as an error, so check exit codes instead.
$ErrorActionPreference = "Continue"
$mobile = Split-Path $PSScriptRoot -Parent

docker build -t butce-defteri-build "$PSScriptRoot"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$run = @("run", "--rm",
    "-v", "${mobile}:/src:ro", "-v", "${mobile}\dist:/out",
    "-v", "flet-build-home:/root", "-v", "flet-build-work:/work")
# Upload key (never in the repo): upload-keystore.jks + signing.env (FLET_ANDROID_SIGNING_* passwords and alias).
$keys = if ($env:BD_KEYSTORE_DIR) { $env:BD_KEYSTORE_DIR } else { Join-Path $HOME "keys\butce-defteri" }
if ($Target -eq "aab" -or $env:BD_KEYSTORE_DIR) {
    if (-not (Test-Path (Join-Path $keys "upload-keystore.jks"))) { Write-Error "Upload key not found in $keys"; exit 1 }
    $run += @("-v", "${keys}:/keys:ro", "--env-file", (Join-Path $keys "signing.env"),
        "-e", "FLET_ANDROID_SIGNING_KEY_STORE=/keys/upload-keystore.jks")
}
docker @run butce-defteri-build $Target $BuildNumber
exit $LASTEXITCODE
