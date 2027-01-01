@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Download Google Android SDK Platform-Tools 37.0.0 for Windows.
echo Terms: https://developer.android.com/studio/terms
echo Destination: "%~dp0adb\platform-tools"
choice /M "Accept the Android SDK terms and install locally"
if not "%errorlevel%"=="1" exit /b 1
powershell.exe -NoProfile -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$target = Join-Path $PWD 'adb\platform-tools';" ^
  "if (Test-Path -LiteralPath $target) { throw 'Destination already exists. No files replaced.' };" ^
  "$temp = New-Item -ItemType Directory -Path (Join-Path $PWD ([guid]::NewGuid().ToString()));" ^
  "try {" ^
  "  $zip = Join-Path $temp.FullName 'tools.zip'; $ProgressPreference = 'SilentlyContinue';" ^
  "  Invoke-WebRequest -UseBasicParsing -Uri 'https://dl.google.com/android/repository/platform-tools_r37.0.0-win.zip' -OutFile $zip;" ^
  "  if ((Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash -ne '4FE305812DB074CEA32903A489D061EB4454CBC90A49E8FEA677F4B7AF764918') { throw 'Invalid SHA256' };" ^
  "  Expand-Archive -LiteralPath $zip -DestinationPath $temp.FullName;" ^
  "  [IO.Directory]::CreateDirectory((Split-Path $target)) | Out-Null;" ^
  "  [IO.Directory]::Move((Join-Path $temp.FullName 'platform-tools'), $target);" ^
  "  Write-Host 'Installed. Restart Maa Zero.'" ^
  "} finally { Remove-Item -LiteralPath $temp.FullName -Recurse -Force }"
if errorlevel 1 (
  pause
  exit /b 1
)
