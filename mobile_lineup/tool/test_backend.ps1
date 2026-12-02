# Isolated test backend for device tests (docker-compose.test.yml, project lineup_test, 127.0.0.1:8001).
# This PC runs production: every command here names the test file and project explicitly, never the live stack.
# Usage: powershell -File mobile_lineup\tool\test_backend.ps1 up|setup|logs|down|reset
#   up     start db + redis + web (reuses the built image, no build)
#   setup  migrate + Line Up client app, legal texts, demo cards and card sets (test DB only)
#   logs   follow the web log
#   down   stop (data kept)
#   reset  stop and delete the TEST database volume (lineup_test_test_postgres)
param([Parameter(Mandatory = $true)][ValidateSet("up", "setup", "logs", "down", "reset")][string]$Action)

$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$compose = @("compose", "-p", "lineup_test", "-f", (Join-Path $root "docker-compose.test.yml"))

function Invoke-Test([string[]]$Arguments) {
    & docker @compose @Arguments
    if ($LASTEXITCODE -ne 0) { throw "docker $($compose + $Arguments -join ' ') failed" }
}

function Invoke-Manage([string[]]$Arguments) { Invoke-Test (@("exec", "-T", "web", "python", "manage.py") + $Arguments) }

switch ($Action) {
    "up" { Invoke-Test @("up", "-d", "db", "redis", "web") }
    "setup" {
        Invoke-Manage @("migrate", "--noinput")
        Invoke-Manage @("create_client_app", "lineup", "Line Up")
        Invoke-Manage @("shell", "-c", "from accounts.models import ClientApp; ClientApp.objects.filter(slug='lineup').update(allow_guests=True)")
        Invoke-Manage @("publish_legal_documents", "lineup")
        Invoke-Manage @("seed_lineup_demo")
        Invoke-Manage @("load_lineup_sets")
    }
    "logs" { Invoke-Test @("logs", "-f", "web") }
    "down" { Invoke-Test @("down") }
    "reset" { Invoke-Test @("down", "-v") }
}
