[CmdletBinding()]
param(
    [Parameter(Mandatory)] [ValidateSet('Test','Install','Restore')] [string]$Action,
    [Parameter(Mandatory)] [string]$GameRoot,
    [string]$RendererManifestPath,
    [string]$PayloadRoot,
    [string]$StatePath,
    [switch]$AllowCandidate
)

$ErrorActionPreference = 'Stop'
if (-not $RendererManifestPath) { $RendererManifestPath = Join-Path $PSScriptRoot '..\manifests\renderer-bundle.json' }
if (-not $PayloadRoot) { $PayloadRoot = Join-Path $PSScriptRoot '..\renderer' }
function Resolve-Absolute([string]$Path) { (Resolve-Path -LiteralPath $Path -ErrorAction Stop).Path }
function Read-Json([string]$Path) { Get-Content -LiteralPath $Path -Raw -Encoding utf8 | ConvertFrom-Json }
function Get-Hash([string]$Path) { $sha=[Security.Cryptography.SHA256]::Create();try{([BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($Path)))).Replace('-','')}finally{$sha.Dispose()} }
function Get-BytesHash([byte[]]$Bytes) { $sha=[Security.Cryptography.SHA256]::Create();try{([BitConverter]::ToString($sha.ComputeHash($Bytes))).Replace('-','')}finally{$sha.Dispose()} }
function Same([string]$Path,[string]$Hash) { (Test-Path -LiteralPath $Path -PathType Leaf) -and (Get-Hash $Path) -eq $Hash }
function Write-AtomicJson([string]$Path,[object]$Value) { $directory=Split-Path -Parent $Path;New-Item -ItemType Directory -Path $directory -Force|Out-Null;$temporary=Join-Path $directory ('.'+[IO.Path]::GetFileName($Path)+'.'+[guid]::NewGuid().ToString('N')+'.tmp');[IO.File]::WriteAllText($temporary,($Value|ConvertTo-Json -Depth 32),[Text.UTF8Encoding]::new($false));Move-Item -LiteralPath $temporary -Destination $Path -Force }
function Relative([string]$Path) { $Path.Replace('/','\') }
function Require([bool]$Condition,[string]$Message) { if(-not $Condition){throw $Message} }

$game=Resolve-Absolute $GameRoot
$manifestPath=Resolve-Absolute $RendererManifestPath
$payload=Resolve-Absolute $PayloadRoot
$manifest=Read-Json $manifestPath
if(-not $StatePath){$StatePath=Join-Path $game 'bg2hd\state\renderer-files.json'}
$expectedPaths=@(
    'InfinityEngine-Enhancer.dll','InfinityEngine-Enhancer.sample.ini',
    'iee-textures/iee_water_dudv.rgba','iee-textures/iee_water_foam.rgba',
    'iee-textures/iee_water_normal.rgba','iee-textures/README.md',
    'override/fpDraw.glsl','override/fpFONT.glsl','override/fpSEAM.glsl',
    'override/fpSELECT.glsl','override/fpSprite.glsl','override/fpTone.glsl',
    'override/fpYUV.glsl','override/fpYUVGRY.glsl','override/M_IEEE.lua'
)
$eligibleStatuses=@('integrated-awaiting-clean-lifecycle-test','integrated-in-place-awaiting-user-lifecycle-test')
if($AllowCandidate){$eligibleStatuses+= 'frozen-awaiting-clean-game-validation'}
Require ($manifest.status -in $eligibleStatuses) "Bundle renderer non eligible : $($manifest.status)"
$manifestPaths=@($manifest.files|ForEach-Object{[string]$_.path})
$tooltipHelper='EEex_scripts/BG2HD_TooltipHover_Patch.lua'
$tooltipTarget='EEex_scripts/EEex_UncapFPS_Patch.lua'
$stockTooltipHash='8E4D9506DDB1AE2EBE16E34BA07D89BA9E4671FCF6C0CF1946A7849A160FF002'
$patchedTooltipHash='0B5C59D89F9F06910C717F61C5687DB4E41F24790535121F389F55CCAA82DDFE'
$tooltipBytes=$null
if($manifestPaths -contains $tooltipHelper){$expectedPaths+= $tooltipHelper}
Require (-not (Compare-Object ($expectedPaths|Sort-Object) ($manifestPaths|Sort-Object))) 'Inventaire renderer inattendu.'
foreach($file in @($manifest.files)){
    $source=Join-Path $payload (Relative $file.path)
    Require (Test-Path -LiteralPath $source -PathType Leaf) "Payload renderer absent : $($file.path)"
    Require ((Get-Item -LiteralPath $source).Length -eq [int64]$file.bytes -and (Get-Hash $source) -eq $file.sha256) "Payload renderer invalide : $($file.path)"
}
$runtimeFiles=@($manifest.files|Where-Object{$_.path -ne 'InfinityEngine-Enhancer.sample.ini'})
# EET ships its own film shader (transparent flames on the Siege of Dragonspear title): keep it.
if(Test-Path -LiteralPath (Join-Path $game 'override/EET.flag') -PathType Leaf){$runtimeFiles=@($runtimeFiles|Where-Object{$_.path -ne 'override/fpYUV.glsl'})}
if($manifestPaths -contains $tooltipHelper){
    # Generate the precise one-line patch from the pinned official EEex copy.
    # Only BG2 HD's Lua helper belongs to the archive.
    $stock=Join-Path $game 'EEex/copy/EEex_scripts/EEex_UncapFPS_Patch.lua'
    Require (Same $stock $stockTooltipHash) 'Script tooltip officiel EEex 1.2.0 absent ou modifie.'
    $old='EEex_JITAt(EEex_Label("Hook-uiDrawMenuStack()-FirstInstruction"), {"jmp #L(EEex::Override_uiDrawMenuStack)"})'
    $new='EEex_DoFile("BG2HD_TooltipHover_Patch")'
    $text=[Text.Encoding]::UTF8.GetString([IO.File]::ReadAllBytes($stock))
    Require ([regex]::Matches($text,[regex]::Escape($old)).Count -eq 1) 'Point de patch tooltip EEex inattendu.'
    $tooltipBytes=[Text.Encoding]::UTF8.GetBytes($text.Replace($old,$new))
    Require ((Get-BytesHash $tooltipBytes) -eq $patchedTooltipHash) 'Patch tooltip EEex genere invalide.'
    $runtimeFiles+= [pscustomobject]@{path=$tooltipTarget;bytes=$tooltipBytes.Length;sha256=$patchedTooltipHash}
}
function Read-State(){if(Test-Path -LiteralPath $StatePath){Read-Json $StatePath}else{$null}}
# EEex reinstalled by WeiDU, while another mod is removed, puts its own script back: the exact original is not a foreign change.
function Test-Original([object]$Record){$Record.existed_before -and (Same (Join-Path $game (Relative $Record.path)) $Record.before_sha256)}
function Assert-OwnState([object]$State){
    Require ($State.schema_version -eq 1 -and $State.game_root -eq $game) 'Etat renderer associe a un autre jeu.'
    foreach($record in @($State.files)){
        $target=Join-Path $game (Relative $record.path)
        Require ((Same $target $record.installed_sha256) -or (Test-Original $record)) "Renderer modifie hors BG2HD : $($record.path)"
    }
}
function New-Records([object[]]$Files){
    $records=@()
    foreach($file in $Files){
        $target=Join-Path $game (Relative $file.path);$present=Test-Path -LiteralPath $target -PathType Leaf;$before=$null;$backup=$null
        if($file.path -eq $tooltipTarget){Require ((Same $target $stockTooltipHash) -or (Same $target $patchedTooltipHash)) 'Script tooltip actif EEex modifie hors BG2HD.'}
        if($present){$before=Get-Hash $target;$backup=Join-Path (Split-Path -Parent $StatePath) ('renderer-backups\'+(Relative $file.path));New-Item -ItemType Directory -Path (Split-Path -Parent $backup) -Force|Out-Null;Copy-Item -LiteralPath $target -Destination $backup;if(-not(Same $backup $before)){throw "Sauvegarde renderer invalide : $($file.path)"}}
        $records += [ordered]@{path=$file.path;existed_before=$present;before_sha256=$before;backup_path=$backup;installed_sha256=$file.sha256}
    }
    return @($records)
}
function Restore-Records([object[]]$Records,[switch]$OnlyPublished){
    foreach($record in $Records){
        $target=Join-Path $game (Relative $record.path)
        if(Test-Original $record){continue}
        if(-not(Same $target $record.installed_sha256)){if($OnlyPublished){continue};throw "Refus de restaurer un renderer modifie : $($record.path)"}
        if($record.existed_before){Require (Same $record.backup_path $record.before_sha256) "Sauvegarde renderer invalide : $($record.path)";Copy-Item -LiteralPath $record.backup_path -Destination $target -Force;Require (Same $target $record.before_sha256) "Restauration renderer invalide : $($record.path)"}
        else{Remove-Item -LiteralPath $target -ErrorAction Stop}
    }
}
function Install-Renderer(){
    $state=Read-State
    $previousState=$null
    $rollback=@{}
    if($state -and $state.phase -eq 'installed'){
        Assert-OwnState $state
        $sameBundle=($state.bundle_id -eq $manifest.bundle_id -and $state.manifest_sha256 -eq (Get-Hash $manifestPath))
        if($sameBundle -and -not @($state.files|Where-Object{-not(Same (Join-Path $game (Relative $_.path)) $_.installed_sha256)}).Count){return}
        $previousState=$state|ConvertTo-Json -Depth 32|ConvertFrom-Json
        $ownedPaths=@($state.files|ForEach-Object{$_.path})
        $added=@($runtimeFiles|Where-Object{$_.path -notin $ownedPaths})
        $state.files=@($state.files)+@(New-Records $added)
        foreach($record in @($state.files)){
            $next=@($runtimeFiles|Where-Object{$_.path -eq $record.path})
            Require ($next.Count -eq 1) "Chemin renderer absent du nouveau bundle : $($record.path)"
            $record.installed_sha256=$next[0].sha256
        }
        $state.phase='prepared-update'
        Write-AtomicJson $StatePath $state
    } elseif($state -and $state.phase -notin @('uninstalled')){throw "Etat renderer non installable : $($state.phase)"}
    if(-not $state -or $state.phase -eq 'uninstalled'){
        $state=[ordered]@{schema_version=1;phase='prepared';game_root=$game;bundle_id=$manifest.bundle_id;manifest_sha256=(Get-Hash $manifestPath);files=(New-Records $runtimeFiles);created_at=(Get-Date).ToUniversalTime().ToString('o')}
        Write-AtomicJson $StatePath $state
    }
    try{
        foreach($record in @($state.files)){
            $source=Join-Path $payload (Relative $record.path);$target=Join-Path $game (Relative $record.path)
            if(Same $target $record.installed_sha256){continue}
            $rollback[$target]=if(Test-Path -LiteralPath $target -PathType Leaf){,([IO.File]::ReadAllBytes($target))}else{$null}
            New-Item -ItemType Directory -Path (Split-Path -Parent $target) -Force|Out-Null
            if($record.path -eq $tooltipTarget){[IO.File]::WriteAllBytes($target,$tooltipBytes)}else{Copy-Item -LiteralPath $source -Destination $target -Force}
            Require (Same $target $record.installed_sha256) "Publication renderer invalide : $($record.path)"
        }
        $state.phase='installed';$state.bundle_id=$manifest.bundle_id;$state.manifest_sha256=Get-Hash $manifestPath;$state|Add-Member -Force -NotePropertyName installed_at -NotePropertyValue ((Get-Date).ToUniversalTime().ToString('o'));Write-AtomicJson $StatePath $state
    }catch{
        foreach($target in $rollback.Keys){
            if($null -ne $rollback[$target]){[IO.File]::WriteAllBytes($target,$rollback[$target])}
            elseif(Test-Path -LiteralPath $target){Remove-Item -LiteralPath $target -ErrorAction Stop}
        }
        if($previousState){Write-AtomicJson $StatePath $previousState}
        else{$state.phase='uninstalled';$state|Add-Member -Force -NotePropertyName rollback_at -NotePropertyValue ((Get-Date).ToUniversalTime().ToString('o'));Write-AtomicJson $StatePath $state}
        throw
    }
}
function Restore-Renderer(){
    $state=Read-State
    if(-not $state -or $state.phase -eq 'uninstalled'){return}
    Require ($state.phase -eq 'installed') "Etat renderer non restaurable : $($state.phase)"
    Assert-OwnState $state
    Restore-Records @($state.files)
    $state.phase='uninstalled';$state|Add-Member -Force -NotePropertyName uninstalled_at -NotePropertyValue ((Get-Date).ToUniversalTime().ToString('o'));Write-AtomicJson $StatePath $state
}

switch($Action){
    'Test' {$state=Read-State;if($state -and $state.phase -eq 'installed'){Assert-OwnState $state};[ordered]@{bundle_id=$manifest.bundle_id;state=if($state){$state.phase}else{'ready'};payload_root=$payload}|ConvertTo-Json;exit 0}
    'Install' {Install-Renderer;exit 0}
    'Restore' {Restore-Renderer;exit 0}
}
