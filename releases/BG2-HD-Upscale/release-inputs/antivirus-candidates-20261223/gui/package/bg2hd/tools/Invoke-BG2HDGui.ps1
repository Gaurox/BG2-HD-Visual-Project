# Entry point used by Install-BG2HD-GUI.exe and Uninstall-BG2HD-GUI.exe.
# Runs Install-BG2HD.ps1 from this folder and returns UTF-8 text to the window.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidateSet('Install', 'Inspect', 'InspectUninstall', 'Uninstall')][string]$Action,
    [Parameter(Mandatory = $true)][string]$GameRoot,
    [Parameter(Mandatory = $true)][string]$GuiPackageRoot,
    [string]$UiLanguage,
    [string]$GuiRequestPath,
    [string]$EEexInstallerPath,
    [switch]$DownloadEEex,
    [ValidateSet('keep-eeex', 'full-vanilla')][string]$GuiUninstallMode
)

[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try {
    & (Join-Path $PSScriptRoot 'Install-BG2HD.ps1') -NonInteractive @PSBoundParameters 6>&1 |
        ForEach-Object { [Console]::WriteLine([string]$_) }
    exit $LASTEXITCODE
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
