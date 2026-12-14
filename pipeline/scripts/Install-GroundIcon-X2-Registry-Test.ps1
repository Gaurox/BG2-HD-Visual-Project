[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Run,
    [ValidateSet('Install', 'Verify', 'Restore')][string]$Mode = 'Install'
)
# Swap only iee-assets/icons/GroundItems-X2.registry (DLL and INI untouched).
# The run comes from pack_ground_icon_x2_test.py; receipt = <run>/installation.json.

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'ThinInstall.ps1')

$game = Resolve-WorkspaceInput 'config://bg2ee_game_root' -RequireExisting
$runDir = Resolve-WorkspaceInput "icons/batches/$Run" -RequireExisting
$receipt = Join-Path $runDir 'installation.json'
$packName = 'iee-assets/icons/GroundItems-X2.registry'
$target = Resolve-ChildPath $game $packName

function Assert-Installed($State) {
    if ($State.status -notin @('installed-pending-qa', 'validated-installed')) { throw 'Le test ne figure pas comme installé.' }
    if ((Get-FileSha256 $target) -ne $State.installed_sha256) { throw "Registre installé modifié : $packName" }
}

if ($Mode -eq 'Verify') {
    $state = Read-JsonFile $receipt
    Assert-Installed $state
    $state | Select-Object status, asset_count, installed_sha256, installed_at_utc
    return
}

Assert-GameClosed
if ($Mode -eq 'Restore') {
    $state = Read-JsonFile $receipt
    Assert-Installed $state
    $backup = Resolve-ChildPath $runDir $state.backup -RequireExisting
    if ((Get-FileSha256 $backup) -ne $state.original_sha256) { throw 'Sauvegarde altérée.' }
    Copy-FileAtomic $backup $target
    $state.status = 'restored'
    Write-JsonAtomic $receipt $state
    $state | Select-Object status, original_sha256
    return
}

if (Test-Path -LiteralPath $receipt) {
    $existing = Read-JsonFile $receipt
    if ($existing.status -ne 'restored') { Assert-Installed $existing; return $existing }
}
$manifest = Read-JsonFile (Join-Path $runDir 'runtime.json')
$pack = Resolve-WorkspaceInput $manifest.registry -RequireExisting
if ((Get-FileSha256 $pack) -ne $manifest.registry_sha256 -or @($manifest.asset_ids).Count -ne 67) {
    throw 'Registre candidat incohérent avec runtime.json.'
}
$ini = [IO.File]::ReadAllText((Resolve-ChildPath $game 'InfinityEngine-Enhancer.ini' -RequireExisting))
if ((Get-IniValue $ini 'Shaders' 'EnableGroundItemIconX2') -ne 'true') {
    throw 'EnableGroundItemIconX2 doit déjà être actif dans le jeu.'
}
if (-not (Test-Path -LiteralPath $target -PathType Leaf)) { throw "Registre actuel absent : $packName" }

$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffffffZ')
$backupRelative = "backups/$stamp/GroundItems-X2.registry"
$backup = Resolve-ChildPath $runDir $backupRelative
$original = Get-FileSha256 $target
Copy-FileAtomic $target $backup
if ((Get-FileSha256 $backup) -ne $original) { throw 'Échec de sauvegarde.' }
Copy-FileAtomic $pack $target
$installed = Get-FileSha256 $target
if ($installed -ne $manifest.registry_sha256) {
    Copy-FileAtomic $backup $target
    throw 'Échec de vérification ; registre d''origine restauré.'
}
$state = [ordered]@{
    schema = 'bg2-ground-items-x2-registry-test-install-v1'
    status = 'installed-pending-qa'
    installed_at_utc = [DateTime]::UtcNow.ToString('o')
    game_root = $game
    asset_count = @($manifest.asset_ids).Count
    relative_path = $packName
    backup = $backupRelative
    original_sha256 = $original
    installed_sha256 = $installed
}
Write-JsonAtomic $receipt $state
[pscustomobject]$state | Select-Object status, asset_count, original_sha256, installed_sha256
