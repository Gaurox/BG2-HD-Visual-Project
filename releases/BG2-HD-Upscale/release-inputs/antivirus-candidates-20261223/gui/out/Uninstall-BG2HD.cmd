@echo off
rem BG2 HD Visual Project - text uninstaller. Runs the readable script bg2hd\tools\Install-BG2HD.ps1.
setlocal
set "SCRIPT=%~dp0bg2hd\tools\Install-BG2HD.ps1"
if not exist "%SCRIPT%" (
  echo BG2 HD Visual Project script not found: "%SCRIPT%"
  pause
  exit /b 2
)
set "ACTION=-Action Uninstall"
echo(%* | "%SystemRoot%\System32\findstr.exe" /i /c:"-Action" >nul && set "ACTION="
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" %ACTION% %*
set "RESULT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %RESULT%
