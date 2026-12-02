# Every connected Android device (phone over USB / wireless adb, emulator) reaches the TEST backend:
# device localhost:8000 -> this PC's 127.0.0.1:8001 (docker-compose.test.yml, start it with tool\test_backend.ps1 up).
# This PC runs production: port 80 is the live nginx, so devices are never pointed there. Rules are lost when a
# device reconnects: run before each launch. Usage: powershell -File tool\adb_reverse.ps1
# App: flutter run --dart-define=API_URL=http://127.0.0.1:8000/api/v1
$adb = Join-Path $env:USERPROFILE "Android\sdk\platform-tools\adb.exe"
$ids = & $adb devices | Select-String "`tdevice$" | ForEach-Object { ($_ -split "`t")[0] }
if (-not $ids) {
    Write-Error "No Android device connected (adb devices). Connect the phone or start the emulator."
    exit 1
}
foreach ($id in $ids) {
    & $adb -s $id reverse tcp:8000 tcp:8001 | Out-Null
    Write-Host "adb reverse tcp:8000 -> tcp:8001 (test backend) on $id"
}
