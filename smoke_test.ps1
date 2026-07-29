$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$exe = Join-Path $PSScriptRoot "dist\CodeDrake\CodeDrake.exe"
if (-not (Test-Path $exe)) { throw "EXE not found. Run build.ps1 first." }
$oldQtPlatform = $env:QT_QPA_PLATFORM
$env:QT_QPA_PLATFORM = "offscreen"
try {
    & $exe --smoke-test
    if ($LASTEXITCODE -ne 0) { throw "Smoke test failed with exit code $LASTEXITCODE." }
}
finally {
    if ($null -eq $oldQtPlatform) { Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue }
    else { $env:QT_QPA_PLATFORM = $oldQtPlatform }
}
Write-Host "Packaged EXE smoke test passed."
