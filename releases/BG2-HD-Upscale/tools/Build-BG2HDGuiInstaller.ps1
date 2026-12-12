[CmdletBinding()]
param(
    [string]$OutputDirectory,
    [string]$InstallerScript,
    [string]$SelectionScript,
    [string]$InstallOptions,
    [switch]$Uninstaller
)

$ErrorActionPreference = 'Stop'
$release = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$workspace = (Resolve-Path -LiteralPath (Join-Path $release '../..')).Path
if (-not $OutputDirectory) { $OutputDirectory = Join-Path $release 'dist-local/gui' }
$name = if ($Uninstaller) { 'Uninstall-BG2HD-GUI.exe' } else { 'Install-BG2HD-GUI.exe' }
$output = Join-Path ([IO.Path]::GetFullPath($OutputDirectory)) $name
$defines = @()
if ($Uninstaller) { $defines += '/define:BG2HD_UNINSTALLER' }
$compiler = Join-Path $env:windir 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$icon = Join-Path $release 'bootstrap/BG2HD.ico'
$banners = Join-Path $workspace 'visuels/bannieres/sans-titre-ni-logo'
$references = @(Get-ChildItem -LiteralPath $banners -Filter '*-1080p-REF.png' -File)
if ($references.Count -ne 1) { throw "Une seule banniere 1080p de reference est attendue dans $banners." }
if (-not $InstallerScript) { $InstallerScript = Join-Path $release 'bg2hd/tools/Install-BG2HD.ps1' }
if (-not $SelectionScript) { $SelectionScript = Join-Path $release 'bg2hd/tools/bg2hd-install-selection.ps1' }
if (-not $InstallOptions) { $InstallOptions = Join-Path $release 'manifests/install-options.json' }
$resources = [ordered]@{
    'startup.png' = $references[0].FullName
    'BG2HD.ico' = $icon
    'Install-BG2HD.ps1' = (Resolve-Path -LiteralPath $InstallerScript).Path
    'bg2hd-install-selection.ps1' = (Resolve-Path -LiteralPath $SelectionScript).Path
    'install-options.json' = (Resolve-Path -LiteralPath $InstallOptions).Path
    'bg2hd-locales.txt' = Join-Path $release 'bg2hd/tools/bg2hd-locales.txt'
}
$embedded = foreach ($resource in $resources.GetEnumerator()) {
    if (-not (Test-Path -LiteralPath $resource.Value -PathType Leaf)) { throw "Ressource absente : $($resource.Value)" }
    "/resource:$($resource.Value),$($resource.Key)"
}
New-Item -ItemType Directory -Path (Split-Path -Parent $output) -Force | Out-Null
& $compiler /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 "/out:$output" "/win32icon:$icon" `
    /reference:System.dll /reference:System.Core.dll /reference:System.Drawing.dll `
    /reference:System.Windows.Forms.dll /reference:System.Web.Extensions.dll @defines @embedded `
    (Join-Path $release 'bootstrap/Install-BG2HD-GUI.cs') (Join-Path $release 'bootstrap/BG2HDGuiBackend.cs') `
    (Join-Path $release 'bootstrap/BG2HDLocalization.cs')
if ($LASTEXITCODE -ne 0) { throw "Compilation de $name echouee (code $LASTEXITCODE)." }
Get-Item -LiteralPath $output
