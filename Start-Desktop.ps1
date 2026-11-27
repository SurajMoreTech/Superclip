param([Parameter(Position=0, ValueFromRemainingArguments=$true)][string[]]$Sources)
$ErrorActionPreference = 'Stop'

$python = $env:SUPOCLIP_DESKTOP_PYTHON
if (!$python) {
    $candidates = @(
        (Join-Path $PSScriptRoot 'backend\.venv\Scripts\python.exe'),
        (Join-Path $PSScriptRoot '.venv\Scripts\python.exe')
    )
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) {
            $python = $candidate
            break
        }
    }
}
if (!$python) {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $python = $cmd.Source }
}
if (!$python -or !(Test-Path -LiteralPath $python)) {
    throw 'Python environment not found. Create backend\.venv (for example: cd backend && uv sync) or set SUPOCLIP_DESKTOP_PYTHON.'
}

if (!$env:SHERPA_MODEL_DIR) {
    $modelCandidates = @(
        (Join-Path $PSScriptRoot 'models\parakeet-int8'),
        (Join-Path $PSScriptRoot 'models\sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8')
    )
    foreach ($modelDir in $modelCandidates) {
        if (Test-Path -LiteralPath $modelDir) {
            $env:SHERPA_MODEL_DIR = $modelDir
            break
        }
    }
}

$env:PYTHONPATH = Join-Path $PSScriptRoot 'backend'
if (!$Sources) {
    & $python -m src.desktop_web
} else {
    & $python -m src.desktop @Sources
}
exit $LASTEXITCODE
