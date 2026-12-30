$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$Version = (Get-Content (Join-Path $PSScriptRoot '../mac/VERSION') -Raw).Trim()
$Out = Join-Path $Root 'dist'
$Stage = Join-Path $Out 'windows-stage'
Remove-Item $Stage -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path (Join-Path $Stage 'app') | Out-Null
$Archive = Join-Path $Out 'source.tar'
git -C $Root archive --format=tar --output=$Archive HEAD -- . ':(exclude)audiobooks' ':(exclude)books' ':(exclude)pro_outputs' ':(exclude)notebooks*' ':(exclude)test_artifacts' ':(exclude)_archive' ':(exclude).claude' ':(exclude)packaging'
tar -xf $Archive -C (Join-Path $Stage 'app')
Remove-Item $Archive -Force
Copy-Item (Join-Path $PSScriptRoot 'Launch-Amrit-Virasat.bat') $Stage
Copy-Item (Join-Path $PSScriptRoot 'launcher.ps1') $Stage
Copy-Item (Join-Path $PSScriptRoot '../mac/first_run.py') $Stage
Copy-Item (Join-Path $PSScriptRoot '../mac/VERSION') $Stage
$Uv = if ($env:UV_BIN) { $env:UV_BIN } else { (Get-Command uv).Source }
Copy-Item $Uv (Join-Path $Stage 'uv.exe')
$Zip = Join-Path $Out "AmritVirasat-$Version-Windows-x64.zip"
Remove-Item $Zip -Force -ErrorAction SilentlyContinue
Compress-Archive -Path (Join-Path $Stage '*') -DestinationPath $Zip
Write-Output "built $Zip"
