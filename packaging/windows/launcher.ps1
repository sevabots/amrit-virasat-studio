$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Data = Join-Path $env:LOCALAPPDATA 'Amrit Virasat'
$App = Join-Path $Data 'app'
$Venv = Join-Path $Data 'venv'
$Bin = Join-Path $Data 'bin'
$Uv = Join-Path $Root 'uv.exe'
New-Item -ItemType Directory -Force -Path $Data, $Bin | Out-Null
$Version = (Get-Content (Join-Path $Root 'VERSION') -Raw).Trim()
if ((Get-Content (Join-Path $App '.bundle_version') -Raw -ErrorAction SilentlyContinue) -ne $Version) {
  New-Item -ItemType Directory -Force -Path $App | Out-Null
  Copy-Item (Join-Path $Root 'app/*') $App -Recurse -Force
  Set-Content (Join-Path $App '.bundle_version') $Version -NoNewline
}
$env:UV_PYTHON_INSTALL_DIR = Join-Path $Data 'python'
$env:UV_CACHE_DIR = Join-Path $Data 'uv-cache'
$env:UV_PYTHON_PREFERENCE = 'only-managed'
$Hash = (Get-FileHash (Join-Path $App 'requirements.txt') -Algorithm SHA256).Hash
$Python = Join-Path $Venv 'Scripts/python.exe'
if (!(Test-Path $Python) -or (Get-Content (Join-Path $Venv '.req_hash') -Raw -ErrorAction SilentlyContinue) -ne $Hash) {
  & $Uv python install 3.12
  if ($LASTEXITCODE -ne 0) { throw 'Downloading Python 3.12 failed.' }
  $Base = (& $Uv python find 3.12).Trim()
  if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 was not found.' }
  & $Base (Join-Path $Root 'first_run.py') --uv $Uv --venv $Venv --app $App --bin $Bin
  if ($LASTEXITCODE -ne 0) { throw 'First-time setup failed. Check your internet connection and try again.' }
  Set-Content (Join-Path $Venv '.req_hash') $Hash -NoNewline
}
$env:VIRASAT_APP_HOME = $Data
$env:PATH = "$Bin;$env:PATH"
Set-Location $App
& $Python 'main_v5.py'
exit $LASTEXITCODE
