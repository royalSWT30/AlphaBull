$ErrorActionPreference = "Stop"
$env:DATA_MODE = "hybrid"
$pythonPath = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $pythonPath)) {
    throw "Project virtual environment not found. Follow the setup steps in README.md first."
}

Push-Location $PSScriptRoot
try {
    & $pythonPath -m uvicorn app.main:app --host 0.0.0.0 --port 8000
}
finally {
    Pop-Location
}
