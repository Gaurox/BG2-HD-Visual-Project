[CmdletBinding()]
param([string]$ReleaseRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path,
      [string]$PhysicalHashIndexPath)

$ErrorActionPreference = 'Stop'
$manifestPath = Join-Path $ReleaseRoot 'manifests\release.json'
if (Test-Path -LiteralPath $manifestPath) {
    $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding utf8 | ConvertFrom-Json
    if ($manifest.version -eq '0.1.0-alpha.19') {
        throw 'Pour reconstruire alpha.19 depuis son archive alpha.18, utiliser tools/build_install_options_candidate.py.'
    }
    if ($manifest.version -eq '0.1.0-alpha.18') {
        throw 'Pour reconstruire la projection compacte alpha.18 depuis son archive alpha.17, utiliser tools/build_map_opening_candidate.py.'
    }
    if ($manifest.version -eq '0.1.0-alpha.16') {
        throw 'Pour construire et synchroniser alpha.16, utiliser tools/build_alpha16.py.'
    }
    if ($manifest.version -eq '0.1.0-alpha.15') {
        throw 'La projection alpha.15 conserve le transport compact : utiliser tools/build_volume_candidate.py.'
    }
    if ($manifest.version -eq '0.1.0-alpha.14') {
        throw 'La projection alpha.14 utilise le transport compact : lancer python -B tools/build_complete_candidate.py depuis le dossier release.'
    }
}
$workspace = [IO.Path]::GetFullPath((Join-Path $ReleaseRoot '..\..'))

& (Join-Path $PSScriptRoot 'New-BG2HD-ContentManifest.ps1') `
    -WorkspaceRoot $workspace -OutputPath (Join-Path $ReleaseRoot 'manifests\content.json') -PhysicalHashIndexPath $PhysicalHashIndexPath
& (Join-Path $PSScriptRoot 'New-BG2HD-ComponentManifest.ps1') -ReleaseRoot $ReleaseRoot
& (Join-Path $PSScriptRoot 'Generate-BG2HD-Tp2.ps1') -ReleaseRoot $ReleaseRoot
& (Join-Path $PSScriptRoot 'Sync-BG2HD-PackageMetadata.ps1') -ReleaseRoot $ReleaseRoot
