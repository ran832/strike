# Run Strike locally on Windows. First run sets everything up.
# Usage (PowerShell, in the strike folder):  powershell -ExecutionPolicy Bypass -File run.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = $null
foreach ($c in @("py -3.13", "py -3.12", "py -3.11", "python")) {
  $exe, $arg = $c.Split(" ", 2)
  if (Get-Command $exe -ErrorAction SilentlyContinue) {
    & $exe $arg -c "import sys; sys.exit(sys.version_info < (3,11))" 2>$null
    if ($LASTEXITCODE -eq 0) { $py = $c; break }
  }
}
if (-not $py) {
  Write-Host "Strike needs Python 3.11 or newer."
  Write-Host "Install it with:  winget install Python.Python.3.12   (then run this again)"
  exit 1
}

if (-not (Test-Path .venv)) {
  Write-Host "First run: setting up (about 30 seconds)..."
  $exe, $arg = $py.Split(" ", 2)
  & $exe $arg -m venv .venv
}
& .venv\Scripts\python.exe -m pip install -q --upgrade pip | Out-Null
& .venv\Scripts\python.exe -m pip install -q -e . | Out-Null

Start-Job { Start-Sleep 2; Start-Process "http://localhost:8700" } | Out-Null
Write-Host "Strike running at http://localhost:8700  (Ctrl+C to stop)"
& .venv\Scripts\python.exe -m uvicorn strike.app:app --host 127.0.0.1 --port 8700
