$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = "1"

if (-not (Test-Path ".venv")) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        py -3.12 -m venv .venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        python -m venv .venv
    } else {
        throw "Python 3.12 was not found."
    }
}
$python = ".\.venv\Scripts\python.exe"
& $python -c "import sys; assert sys.version_info[:2] == (3, 12), f'Expected Python 3.12, got {sys.version}'"
& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.txt

Write-Host "[1/5] Running unit tests..."
& $python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Unit tests failed." }

Write-Host "[2/5] Validating transparent art assets..."
& $python scripts\validate_assets.py
if ($LASTEXITCODE -ne 0) { throw "Asset validation failed." }

Write-Host "[3/5] Cleaning old build output..."
Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

Write-Host "[4/5] Building Windows application..."
& $python -m PyInstaller --clean --noconfirm CodeDrake.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$exe = Join-Path $PSScriptRoot "dist\CodeDrake\CodeDrake.exe"
if (-not (Test-Path $exe)) { throw "Expected EXE was not produced: $exe" }

Write-Host "[5/5] Running packaged GUI smoke test..."
$oldQtPlatform = $env:QT_QPA_PLATFORM
$env:QT_QPA_PLATFORM = "offscreen"
try {
    & $exe --smoke-test
    if ($LASTEXITCODE -ne 0) { throw "Packaged EXE smoke test failed with exit code $LASTEXITCODE." }
}
finally {
    if ($null -eq $oldQtPlatform) {
        Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
    } else {
        $env:QT_QPA_PLATFORM = $oldQtPlatform
    }
}

$hash = (Get-FileHash -Algorithm SHA256 $exe).Hash.ToLowerInvariant()
$report = @"
码龙 CodeDrake build verified
Version: $((Get-Content VERSION -Raw).Trim())
Built at: $(Get-Date -Format o)
Python: $(& $python --version)
Unit tests: PASS
Asset validation: PASS
Packaged GUI smoke test: PASS
EXE: $exe
SHA256: $hash
"@
$report | Set-Content -Encoding UTF8 "dist\CodeDrake\BUILD_REPORT.txt"
Write-Host $report
