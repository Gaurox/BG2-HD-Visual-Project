[CmdletBinding()]
param(
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '../dist-local/gui')
)

$ErrorActionPreference = 'Stop'
$release = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$workspace = (Resolve-Path -LiteralPath (Join-Path $release '../..')).Path
$output = Join-Path ([IO.Path]::GetFullPath($OutputDirectory)) 'Install-BG2HD-GUI.exe'
$compiler = Join-Path $env:windir 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
$startup = Get-Content -LiteralPath (Join-Path $release 'bg2hd/manifests/startup-release-candidate.json') -Raw -Encoding utf8 | ConvertFrom-Json
$image = Join-Path $workspace $startup.startup_splash.image.source
$resources = [ordered]@{
    'startup.png' = $image
    'Install-BG2HD.ps1' = (Join-Path $release 'bg2hd/tools/Install-BG2HD.ps1')
    'bg2hd-install-selection.ps1' = (Join-Path $release 'bg2hd/tools/bg2hd-install-selection.ps1')
    'install-options.json' = (Join-Path $release 'manifests/install-options.json')
}
$embedded = foreach ($resource in $resources.GetEnumerator()) {
    if (-not (Test-Path -LiteralPath $resource.Value -PathType Leaf)) { throw "Ressource absente : $($resource.Value)" }
    "/resource:$($resource.Value),$($resource.Key)"
}
New-Item -ItemType Directory -Path (Split-Path -Parent $output) -Force | Out-Null
& $compiler /nologo /target:winexe /platform:x64 /optimize+ /codepage:65001 "/out:$output" `
    /reference:System.dll /reference:System.Core.dll /reference:System.Drawing.dll `
    /reference:System.Windows.Forms.dll /reference:System.Web.Extensions.dll @embedded `
    (Join-Path $release 'bootstrap/Install-BG2HD-GUI.cs') (Join-Path $release 'bootstrap/BG2HDGuiBackend.cs')
if ($LASTEXITCODE -ne 0) { throw "Compilation de l'installateur graphique echouee (code $LASTEXITCODE)." }
Get-Item -LiteralPath $output
