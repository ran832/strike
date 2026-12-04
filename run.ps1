# Run Strike locally on Windows. First run sets everything up.
# Usage (PowerShell, in the strike folder):  powershell -ExecutionPolicy Bypass -File run.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Test-Py($exe, $arg) {
  # Windows PowerShell 5.1 treats native stderr as fatal under "Stop", so relax it for the probe.
  $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
  try {
    $cmd = Get-Command $exe -ErrorAction SilentlyContinue
    if (-not $cmd) { return $false }
    if ($cmd.Source -like "*\WindowsApps\*") { return $false }  # Microsoft Store placeholder
    $a = @(); if ($arg) { $a += $arg }
    & $exe @a -c "import sys; sys.exit(sys.version_info < (3,11))" 2>&1 | Out-Null
    return ($LASTEXITCODE -eq 0)
  } catch { return $false } finally { $ErrorActionPreference = $old }
}

$py = $null
foreach ($c in @("py -3.13", "py -3.12", "py -3.11", "python")) {
  $exe, $arg = $c.Split(" ", 2)
  if (Test-Py $exe $arg) { $py = $c; break }
}
if (-not $py) {
  Write-Host "Strike needs Python 3.11 or newer."
  Write-Host "Install it with:  winget install Python.Python.3.12   (then run this again)"
  exit 1
}

if (-not (Test-Path .venv)) {
  Write-Host "First run: setting up (about 30 seconds)..."
  $exe, $arg = $py.Split(" ", 2)
  $a = @(); if ($arg) { $a += $arg }
  & $exe @a -m venv .venv
  if ($LASTEXITCODE -ne 0) { Write-Host "Could not create .venv"; exit 1 }
}
$ErrorActionPreference = "Continue"
& .venv\Scripts\python.exe -m pip install -q --upgrade pip 2>&1 | Out-Null
& .venv\Scripts\python.exe -m pip install -q -e . 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Host "Package install failed. Run: .venv\Scripts\python.exe -m pip install -e ."; exit 1 }

# Open as its own app window (no tabs, no address bar) using Edge or Chrome.
Start-Job {
  Start-Sleep 3
  $url = "http://localhost:8700"
  $edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
  $chrome = "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"
  if (Test-Path $edge) { Start-Process $edge "--app=$url --window-size=1500,900" }
  elseif (Test-Path $chrome) { Start-Process $chrome "--app=$url --window-size=1500,900" }
  else { Start-Process $url }
} | Out-Null
Write-Host "Strike running at http://localhost:8700  (Ctrl+C to stop)"
& .venv\Scripts\python.exe -m uvicorn strike.app:app --host 127.0.0.1 --port 8700
