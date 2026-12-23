@echo off
rem BG2 HD Visual Project - text installer. Runs the readable script bg2hd\tools\Install-BG2HD.ps1.
setlocal
set "SCRIPT=%~dp0bg2hd\tools\Install-BG2HD.ps1"
if not exist "%SCRIPT%" (
  echo BG2 HD Visual Project script not found: "%SCRIPT%"
  pause
  exit /b 2
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" %*
set "RESULT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RESULT%
