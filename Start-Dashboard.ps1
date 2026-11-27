param([switch]$Build)
$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot 'scripts/native-dashboard.mjs'
if (!$Build) {
    try {
        $health = Invoke-RestMethod 'http://localhost:8000/health' -TimeoutSec 3
        $site = Invoke-WebRequest -UseBasicParsing 'http://localhost:3001' -TimeoutSec 5
        if ($health -and $site.StatusCode -eq 200 -and $site.Content -match 'Super Clip') {
            Start-Process 'http://localhost:3001'
            exit 0
        }
    } catch { }
}
if ($Build) {
    & node $launcher --build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& node $launcher
exit $LASTEXITCODE
