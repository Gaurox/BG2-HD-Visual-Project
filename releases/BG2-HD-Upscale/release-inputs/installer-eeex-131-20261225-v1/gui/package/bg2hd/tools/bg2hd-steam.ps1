[CmdletBinding()]
param(
    [Parameter(Mandatory)] [ValidateSet('Test','Status','Install','Repair','Uninstall','RestoreVanilla')] [string]$Action,
    [string]$GameRoot = (Get-Location).Path,
    [string]$CompatibilityManifestPath,
    [string]$ReleaseManifestPath,
    [string]$RendererManifestPath,
    [string]$RendererPayloadRoot,
    [string]$DesktopPath,
    [switch]$SkipProcessCheck,
    [string]$FaultAfterStep
)

$ErrorActionPreference='Stop'
if (-not $CompatibilityManifestPath) { $CompatibilityManifestPath = Join-Path $PSScriptRoot '..\manifests\runtime-compatibility.json' }
if (-not $ReleaseManifestPath) { $ReleaseManifestPath = Join-Path $PSScriptRoot '..\manifests\release.json' }
if (-not $RendererManifestPath) { $RendererManifestPath = Join-Path $PSScriptRoot '..\manifests\renderer-bundle.json' }
if (-not $RendererPayloadRoot) { $RendererPayloadRoot = Join-Path $PSScriptRoot '..\renderer' }
if (-not $DesktopPath) { $DesktopPath = if ($env:BG2HD_DESKTOP_PATH) { $env:BG2HD_DESKTOP_PATH } else { [Environment]::GetFolderPath('Desktop') } }
function Absolute([string]$p){(Resolve-Path -LiteralPath $p -ErrorAction Stop).Path}
function Hash([string]$p){$sha=[Security.Cryptography.SHA256]::Create();try{([BitConverter]::ToString($sha.ComputeHash([IO.File]::ReadAllBytes($p)))).Replace('-','')}finally{$sha.Dispose()}}
function Json([string]$p){Get-Content -LiteralPath $p -Raw -Encoding utf8|ConvertFrom-Json}
function Write-AtomicJson([string]$p,[object]$o){$d=Split-Path -Parent $p;New-Item -ItemType Directory -Path $d -Force|Out-Null;$t=Join-Path $d ('.'+[IO.Path]::GetFileName($p)+'.'+[guid]::NewGuid().ToString('N')+'.tmp');[IO.File]::WriteAllText($t,($o|ConvertTo-Json -Depth 32),[Text.UTF8Encoding]::new($false));Move-Item -LiteralPath $t -Destination $p -Force}
function Same([string]$p,[string]$h){(Test-Path -LiteralPath $p -PathType Leaf) -and (Hash $p) -eq $h}
function TempNear([string]$p,[string]$tag){Join-Path (Split-Path -Parent $p) ('.'+[IO.Path]::GetFileName($p)+'.bg2hd-'+$tag+'-'+[guid]::NewGuid().ToString('N')+'.tmp')}
function Copy-Verified([string]$from,[string]$to,[string]$expected){Copy-Item -LiteralPath $from -Destination $to -ErrorAction Stop;if((Hash $to)-ne$expected){throw "Empreinte incorrecte apres copie : $to"}}
function Fail-IfRequested([string]$step){if($FaultAfterStep -eq $step){throw "Panne simulee apres $step"}}

$game=Absolute $GameRoot;$compat=Json (Absolute $CompatibilityManifestPath);$release=Json (Absolute $ReleaseManifestPath)
$baldur=Join-Path $game 'Baldur.exe';$real=Join-Path $game 'BaldurReal.exe';$loader=Join-Path $game 'InfinityLoader.exe';$loaderIni=Join-Path $game 'InfinityLoader.ini';$eeex=Join-Path $game 'EEex.dll';$statePath=Join-Path $game 'bg2hd/state/steam-launcher.json';$backupDir=Join-Path $game 'bg2hd/state/backups';$rendererTool=Join-Path $PSScriptRoot 'bg2hd-renderer.ps1';$rendererStatePath=Join-Path $game 'bg2hd/state/renderer-files.json';$rendererTemplate=Join-Path $RendererPayloadRoot 'InfinityEngine-Enhancer.sample.ini'
$splash = $compat.startup_splash
$splashExe = Join-Path $PSScriptRoot '../startup/BG2HD-Splash.exe'
$splashImage = Join-Path $PSScriptRoot '../startup/BG2HD-Startup.png'
$installedImage = Join-Path $game 'BG2HD-Startup.png'
# Without a splash shim the renderer DLL draws the banner itself: Baldur.exe stays a copy of InfinityLoader.exe.
$banner = if ($splash) { $null } else { $compat.startup_banner }
$bannerLog = 'InfinityLoader-startup.log'
# Several EEex versions are accepted, never mixed: checks use the one whose loader is in the game folder.
# Baldur.exe can still be the loader copy of another accepted one, when EEex was updated after BG2HD.
$loaderVersions=@($compat.eeex)+@($compat.eeex.also_accepted|Where-Object{$_})
$loaderCopies=@($loaderVersions|ForEach-Object{[string]$_.files[1].sha256})
$present=$loaderVersions|Where-Object{Same $loader $_.files[1].sha256}|Select-Object -First 1
if($present){$compat.eeex.files=$present.files}
function Test-LoaderCopy([string]$p){(Test-Path -LiteralPath $p -PathType Leaf) -and (Hash $p) -in $loaderCopies}
function State(){if(Test-Path -LiteralPath $statePath){Json $statePath}else{$null}}
function New-TransactionState(){[ordered]@{schema_version=2;transaction_id=[guid]::NewGuid().ToString();mod_version=$release.version;phase='prepared';game_root=$game;launch_mode='steam-shim-in-place';completed_steps=@();files=@();shortcut=$null;startup_splash=$null}}
function Invoke-Renderer([string]$RendererAction){& $rendererTool -Action $RendererAction -GameRoot $game -RendererManifestPath $RendererManifestPath -PayloadRoot $RendererPayloadRoot -StatePath $rendererStatePath|Out-Null;if($LASTEXITCODE -ne 0){throw "Action renderer echouee : $RendererAction"}}
function Ensure-Renderer([object]$state){
    if(-not $state.renderer_files_state){$state|Add-Member -Force -NotePropertyName renderer_files_state -NotePropertyValue $rendererStatePath;Write-AtomicJson $statePath $state}
    Invoke-Renderer 'Install'
    $configTool=Join-Path $PSScriptRoot 'bg2hd-config.ps1';$configState=Join-Path $game 'bg2hd/state/renderer-config.json'
    # The state journal can legitimately survive a full vanilla restore while
    # the INI it described has been removed. Apply is idempotent and must
    # revalidate/recreate the real file on every installation cycle.
    & $configTool -Action Apply -GameRoot $game -CompatibilityManifestPath $CompatibilityManifestPath -StatePath $configState -TemplatePath $rendererTemplate -Owner 'core-steam'
    if($LASTEXITCODE -ne 0){throw 'Fusion renderer echouee.'}
    $state|Add-Member -Force -NotePropertyName renderer_config_state -NotePropertyValue $configState;Write-AtomicJson $statePath $state
}
function Assert-Processes(){if($SkipProcessCheck){return};foreach($name in @('Baldur','BaldurReal','InfinityLoader')){foreach($p in @(Get-Process -Name $name -ErrorAction SilentlyContinue)){try{if($p.Path -and ([IO.Path]::GetFullPath($p.Path)).StartsWith($game,[StringComparison]::OrdinalIgnoreCase)){throw "Processus ouvert : $name ($($p.Id))"}}catch{if($_.Exception.Message -like 'Processus ouvert*'){throw}}}}}
function Assert-Base(){
    if(-not [Environment]::Is64BitOperatingSystem){throw 'Windows x64 requis.'}
    foreach($p in @((Join-Path $game 'chitin.key'),$baldur,$loader,$eeex,(Join-Path $game 'steam_appid.txt'),$loaderIni)){if(-not(Test-Path -LiteralPath $p -PathType Leaf)){throw "Fichier requis absent : $p"}}
    if(-not((Test-Path -LiteralPath (Join-Path $game 'dialog.tlk')) -or (Test-Path -LiteralPath (Join-Path $game 'lang/en_US/dialog.tlk')))){throw 'dialog.tlk absent.'}
    if((Get-Content -LiteralPath (Join-Path $game 'steam_appid.txt') -Raw).Trim() -ne [string]$compat.target_game.steam_app_id){throw 'Steam App ID non supporte.'}
    if(-not(Same $loader $compat.eeex.files[1].sha256) -or -not(Same $eeex $compat.eeex.files[0].sha256)){throw 'EEex ou InfinityLoader non supporte.'}
    $log=Join-Path $game 'WeiDU.log';if(-not(Test-Path -LiteralPath $log)){throw 'WeiDU.log absent.'};$logText=Get-Content -LiteralPath $log -Raw;if($logText -notmatch '(?i)EEEX[/\\]EEEX\.TP2~ #0 #0' -or $logText -notmatch '(?i)EEEX[/\\]EEEX\.TP2~ #0 #1'){throw 'Composants EEex 0/1 absents de WeiDU.log.'}
    Invoke-Renderer 'Test'
    Assert-Processes
}
function Get-Mode(){
    $state=State;$official=$compat.target_game.sha256
    if($state -and $state.phase -eq 'installed' -and (Same $real $official) -and
       ((Test-LoaderCopy $baldur) -or (Test-OwnedSplashShim $state))){return 'installed'}
    if($state -and $state.phase -in @('eeex-retained','vanilla-removal-incomplete') -and (Same $real $official) -and (Test-LoaderCopy $baldur)){return 'eeex-steam'}
    if($state -and $state.phase -in @('installed','vanilla-removal-incomplete') -and (Same $real $official) -and (Same $baldur $official)){return 'steam-repaired'}
    if(-not $state -and (Same $baldur $official) -and -not(Test-Path -LiteralPath $real)){return 'clean'}
    if($state -and $state.phase -in @('uninstalled','vanilla-restored','vanilla-removal-incomplete') -and (Same $baldur $official) -and -not(Test-Path -LiteralPath $real)){return 'clean'}
    # A failed transaction which has already restored the official executable is
    # safe to retry.  Its state file remains as an audit record only.
    if($state -and $state.phase -eq 'failed' -and (Same $baldur $official) -and -not(Test-Path -LiteralPath $real)){return 'clean'}
    return 'foreign'
}
function Set-LoaderIni(){
    $lines=[Collections.Generic.List[string]]::new();Get-Content -LiteralPath $loaderIni|ForEach-Object{$lines.Add($_)};$inGeneral=$false;$nameIndex=-1;$aliasIndex=-1
    for($i=0;$i-lt$lines.Count;$i++){if($lines[$i]-match '^\s*\[(.+?)\]'){$inGeneral=$Matches[1]-ieq'General';continue};if($inGeneral -and $lines[$i]-match '^\s*ExeNames\s*='){$nameIndex=$i};if($inGeneral -and $lines[$i]-match '^\s*ExeSwitchAlias\s*='){$aliasIndex=$i}}
    if($nameIndex-lt 0 -or $aliasIndex-lt 0){throw 'InfinityLoader.ini ne contient pas les cles General attendues.'}
    $names=(($lines[$nameIndex]-split '=',2)[1]-split ','|ForEach-Object{$_.Trim()}|Where-Object{$_ -and $_ -ine 'Baldur.exe' -and $_ -ine 'BaldurReal.exe'});$aliases=(($lines[$aliasIndex]-split '=',2)[1]-split ','|ForEach-Object{$_.Trim()}|Where-Object{$_ -and $_ -notmatch '^(?i)BaldurReal\.exe:'})
    $lines[$nameIndex]='ExeNames='+(@('BaldurReal.exe')+$names -join ',');$lines[$aliasIndex]='ExeSwitchAlias='+(@('BaldurReal.exe:Baldur.exe')+$aliases -join ',')
    $temp=TempNear $loaderIni 'ini';[IO.File]::WriteAllLines($temp,$lines,[Text.UTF8Encoding]::new($false));Move-Item -LiteralPath $temp -Destination $loaderIni -Force
}
function Get-OwnedShortcutPath([object]$shortcut) {
    if (-not $shortcut -or $shortcut.target -notin @($baldur, $loader) -or
        $shortcut.working_directory -ne $game) { return }
    $paths = @("Baldur's Gate II Enhanced Edition - HD.lnk", "Baldur's Gate II Enhanced Edition - HD (BG2HD).lnk") |
        ForEach-Object { Join-Path $DesktopPath $_ }
    if ($shortcut.path -notin $paths -or -not (Test-Path -LiteralPath $shortcut.path -PathType Leaf)) { return }
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut($shortcut.path)
    if ($link.TargetPath -eq $shortcut.target -and $link.WorkingDirectory -eq $game -and
        $link.Arguments -eq [string]$shortcut.arguments -and
        $link.IconLocation -eq $shortcut.icon_location) { return $shortcut.path }
}
function Remove-Shortcut([object]$shortcut) {
    $path = Get-OwnedShortcutPath $shortcut
    if ($path) { Remove-Item -LiteralPath $path }
}

function Test-OwnedSplashShim([object]$state) {
    $state.game_root -eq $game -and $state.startup_splash -and (Same $baldur $state.startup_splash.launcher.sha256)
}
function Test-OwnedStartupImage([object]$state) {
    ($state.startup_splash -and (Same $installedImage $state.startup_splash.image.sha256)) -or
    ($state.startup_banner -and (Same $installedImage $state.startup_banner.image.sha256))
}
function Assert-OwnedSplashImage([object]$state) {
    if ((Test-Path -LiteralPath $installedImage) -and -not (Test-OwnedStartupImage $state)) {
        throw 'BG2HD-Startup.png est deja present ou a ete modifie.'
    }
}
function Assert-SplashPayload() {
    foreach ($file in @(@{path=$splashExe; pin=$splash.launcher}, @{path=$splashImage; pin=$splash.image})) {
        if (-not (Same $file.path $file.pin.sha256) -or (Get-Item -LiteralPath $file.path).Length -ne $file.pin.bytes) {
            throw "Fichier de demarrage non conforme : $($file.path)"
        }
    }
}
function Publish-Verified([string]$source, [string]$target, [string]$expected) {
    $temp = TempNear $target 'startup'
    try {
        Copy-Verified $source $temp $expected
        Move-Item -LiteralPath $temp -Destination $target -Force
    } finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force } }
}
function Publish-Splash([object]$state) {
    Assert-OwnedSplashImage $state
    $shortcutPath = Get-OwnedShortcutPath $state.shortcut
    $previousShortcut = $state.shortcut
    $previousSplash = $state.startup_splash
    $previousBanner = $state.startup_banner
    $before = [ordered]@{}
    foreach ($path in @($installedImage, $baldur, $loaderIni) + @($shortcutPath | Where-Object { $_ })) {
        $before[$path] = if (Test-Path -LiteralPath $path -PathType Leaf) { ,([IO.File]::ReadAllBytes($path)) } else { $null }
    }
    try {
        Publish-Verified $splashImage $installedImage $splash.image.sha256
        Publish-Verified $splashExe $baldur $splash.launcher.sha256
        # r12+ splash: the loader writes its own log (no redirected handles). An r10
        # splash (no loader_log) holds that file itself, so LogFile must stay empty.
        if ($splash.loader_log) { Set-LoaderLog $splash.loader_log } else { Set-LoaderLog '' $bannerLog }
        if ($shortcutPath) { Remove-Item -LiteralPath $shortcutPath }
        $state.shortcut = $null
        if ($state -is [System.Collections.IDictionary]) { $state['startup_splash'] = $splash }
        else { $state | Add-Member -Force -NotePropertyName startup_splash -NotePropertyValue $splash }
        $state | Add-Member -Force -NotePropertyName startup_banner -NotePropertyValue $null
        $state.phase = 'installed'
        Write-AtomicJson $statePath $state
    } catch {
        foreach ($path in $before.Keys) {
            if ($null -ne $before[$path]) {
                $temp = TempNear $path 'restore'
                [IO.File]::WriteAllBytes($temp, $before[$path])
                Move-Item -LiteralPath $temp -Destination $path -Force
            } elseif (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
        }
        $state.shortcut = $previousShortcut
        if ($state -is [System.Collections.IDictionary]) { $state['startup_splash'] = $previousSplash }
        else { $state | Add-Member -Force -NotePropertyName startup_splash -NotePropertyValue $previousSplash }
        $state | Add-Member -Force -NotePropertyName startup_banner -NotePropertyValue $previousBanner
        throw
    }
}
function Set-LoaderLog([string]$value, [string]$only) {
    $lines=[Collections.Generic.List[string]]::new();Get-Content -LiteralPath $loaderIni|ForEach-Object{$lines.Add($_)};$inGeneral=$false;$index=-1
    for($i=0;$i-lt$lines.Count;$i++){if($lines[$i]-match '^\s*\[(.+?)\]'){$inGeneral=$Matches[1]-ieq'General';continue};if($inGeneral -and $lines[$i]-match '^\s*LogFile\s*='){$index=$i}}
    if($index-lt 0){throw 'InfinityLoader.ini ne contient pas la cle LogFile attendue.'}
    $current=($lines[$index]-split '=',2)[1].Trim()
    if($PSBoundParameters.ContainsKey('only') -and $current -ne $only){return}
    if($current -eq $value){return}
    $lines[$index]='LogFile='+$value
    $temp=TempNear $loaderIni 'ini';[IO.File]::WriteAllLines($temp,$lines,[Text.UTF8Encoding]::new($false));Move-Item -LiteralPath $temp -Destination $loaderIni -Force
}
function Assert-BannerPayload() {
    if (-not (Same $splashImage $banner.image.sha256) -or (Get-Item -LiteralPath $splashImage).Length -ne $banner.image.bytes) {
        throw "Fichier de demarrage non conforme : $splashImage"
    }
}
function Publish-Banner([object]$state) {
    Assert-OwnedSplashImage $state
    $loaderHash = $compat.eeex.files[1].sha256
    $before = [ordered]@{}
    foreach ($path in @($installedImage, $baldur, $loaderIni)) {
        $before[$path] = if (Test-Path -LiteralPath $path -PathType Leaf) { ,([IO.File]::ReadAllBytes($path)) } else { $null }
    }
    $previousSplash = $state.startup_splash
    try {
        # An r10 splash shim (or one Steam replaced) becomes the loader copy again.
        if (-not (Same $baldur $loaderHash)) { Publish-Verified $loader $baldur $loaderHash }
        Publish-Verified $splashImage $installedImage $banner.image.sha256
        Set-LoaderLog $bannerLog
        $state | Add-Member -Force -NotePropertyName startup_splash -NotePropertyValue $null
        $state | Add-Member -Force -NotePropertyName startup_banner -NotePropertyValue $banner
        $state.phase = 'installed'
        Write-AtomicJson $statePath $state
    } catch {
        foreach ($path in $before.Keys) {
            if ($null -ne $before[$path]) {
                $temp = TempNear $path 'restore'
                [IO.File]::WriteAllBytes($temp, $before[$path])
                Move-Item -LiteralPath $temp -Destination $path -Force
            } elseif (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
        }
        $state | Add-Member -Force -NotePropertyName startup_splash -NotePropertyValue $previousSplash
        throw
    }
}
function Preflight(){Assert-Base;$mode=Get-Mode;if($mode-eq'foreign'){throw 'Etat executable etranger : aucune ecriture autorisee.'};if($splash){Assert-SplashPayload;Assert-OwnedSplashImage (State)};if($banner){Assert-BannerPayload;Assert-OwnedSplashImage (State)};[ordered]@{game_root=$game;mode=$mode;official_sha256=$compat.target_game.sha256;loader_sha256=$compat.eeex.files[1].sha256}}
# Laptops with two graphics chips: the terrain is torn on the Intel one, so ask Windows for the fast one.
# A choice already made by the player is kept, and a failure here never stops the installation.
$gpuKey='Software\Microsoft\DirectX\UserGpuPreferences'
function Set-GpuPreference(){
    try{
        $key=[Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($gpuKey)
        try{
            $previous=[string]$key.GetValue($real,'')
            if($previous -match '(?i)GpuPreference='){return}
            $value=$previous.TrimEnd(';');if($value){$value+=';'};$value+='GpuPreference=2;'
            $state=State
            $state|Add-Member -Force -NotePropertyName gpu_preference -NotePropertyValue ([ordered]@{value=$value;previous=$previous})
            Write-AtomicJson $statePath $state
            $key.SetValue($real,$value,[Microsoft.Win32.RegistryValueKind]::String)
        }finally{$key.Dispose()}
    }catch{Write-Warning "Preference graphique Windows non reglee : $($_.Exception.Message)"}
}
function Clear-GpuPreference([object]$state){
    $ours=$state.gpu_preference
    if(-not $ours){return}
    try{
        $key=[Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($gpuKey,$true)
        if($key){try{
            if([string]$key.GetValue($real,'') -eq $ours.value){
                if($ours.previous){$key.SetValue($real,$ours.previous,[Microsoft.Win32.RegistryValueKind]::String)}else{$key.DeleteValue($real,$false)}
            }
        }finally{$key.Dispose()}}
    }catch{Write-Warning "Preference graphique Windows non retiree : $($_.Exception.Message)"}
    $state.gpu_preference=$null
}
function Install-Or-Repair([bool]$repair){$pre=Preflight;if($repair -and $pre.mode -ne 'steam-repaired'){throw 'Repair exige un shim installe puis remplace exactement par Steam.'};if(-not $repair -and $pre.mode -notin @('clean','steam-repaired','installed','eeex-steam')){throw 'Installation non autorisee dans cet etat.'}
    $oldState=State
    $newCycle=(-not $oldState) -or $oldState.phase -in @('eeex-retained','vanilla-restored','vanilla-removal-incomplete') -or ($oldState.phase -eq 'failed' -and $pre.mode -eq 'clean')
    $state=if($newCycle){New-TransactionState}else{$oldState}
    $state|Add-Member -Force -NotePropertyName schema_version -NotePropertyValue 2
    $state|Add-Member -Force -NotePropertyName launch_mode -NotePropertyValue 'steam-shim-in-place'
    if($pre.mode -eq 'installed'){
        Ensure-Renderer $state
        if($splash){Publish-Splash $state}elseif($banner){Publish-Banner $state}else{$state.phase='installed';Write-AtomicJson $statePath $state}
        return
    }
    New-Item -ItemType Directory -Path $backupDir -Force|Out-Null;if(-not $state.ini_backup){$iniBackup=Join-Path $backupDir 'InfinityLoader.ini.before-bg2hd';Copy-Item -LiteralPath $loaderIni -Destination $iniBackup -Force;$state|Add-Member -NotePropertyName ini_backup -NotePropertyValue ([ordered]@{path=$iniBackup;sha256=(Hash $iniBackup)})}
    $state.phase='prepared';Write-AtomicJson $statePath $state
    $originalTemp=$null;try{
        Ensure-Renderer $state;$state.completed_steps+='renderer-files-installed';Fail-IfRequested 'renderer-files-installed'
        if($pre.mode -eq 'clean'){$realTemp=TempNear $real 'real';Copy-Verified $baldur $realTemp $pre.official_sha256;Move-Item -LiteralPath $realTemp -Destination $real;$state.completed_steps+= 'baldur-real-created';Fail-IfRequested 'baldur-real-created'}
        $loaderTemp=TempNear $baldur 'loader';Copy-Verified $loader $loaderTemp $pre.loader_sha256;$originalTemp=TempNear $baldur 'previous';Move-Item -LiteralPath $baldur -Destination $originalTemp;Move-Item -LiteralPath $loaderTemp -Destination $baldur;$state.completed_steps+='steam-shim-published';Fail-IfRequested 'steam-shim-published'
        Set-LoaderIni;$state.completed_steps+='loader-ini-merged';Fail-IfRequested 'loader-ini-merged'
        $state.completed_steps+='renderer-config-merged';Fail-IfRequested 'renderer-config-merged'
        if(-not(Same $baldur $pre.loader_sha256) -or -not(Same $real $pre.official_sha256)){throw 'Verification finale du shim echouee.'}
        if($splash){Publish-Splash $state}elseif($banner){Publish-Banner $state}else{
            $state.phase='installed';Write-AtomicJson $statePath $state
        }
        if(Test-Path -LiteralPath $originalTemp){Remove-Item -LiteralPath $originalTemp -ErrorAction SilentlyContinue}
    }catch{try{if($state.renderer_config_state -and(Test-Path -LiteralPath $state.renderer_config_state)){& (Join-Path $PSScriptRoot 'bg2hd-config.ps1') -Action Restore -GameRoot $game -CompatibilityManifestPath $CompatibilityManifestPath -StatePath $state.renderer_config_state};if($state.renderer_files_state){Invoke-Renderer 'Restore'};if($originalTemp -and(Test-Path -LiteralPath $originalTemp)){if(Test-Path -LiteralPath $baldur){Remove-Item -LiteralPath $baldur};Move-Item -LiteralPath $originalTemp -Destination $baldur};if((Test-Path -LiteralPath $real) -and(Same $real $pre.official_sha256) -and $pre.mode -eq 'clean'){Remove-Item -LiteralPath $real};if($state.ini_backup -and(Same $state.ini_backup.path $state.ini_backup.sha256)){Copy-Item -LiteralPath $state.ini_backup.path -Destination $loaderIni -Force};if(-not $splash){Remove-Shortcut $state.shortcut}}catch{};$state.phase='failed';Write-AtomicJson $statePath $state;throw}
}
function Uninstall(){Assert-Base;$state=State;if(-not $state -or $state.phase -notin @('installed','failed')){throw 'Etat BG2 HD installe absent.'};if($state.game_root -ne $game){throw 'Etat associe a un autre dossier de jeu.'};$official=$compat.target_game.sha256;$loaderHash=$compat.eeex.files[1].sha256;if(-not(Same $real $official)){throw 'BaldurReal.exe est inconnu : refus de suppression.'};if(-not((Test-LoaderCopy $baldur) -or (Test-OwnedSplashShim $state) -or ($state.startup_splash -and (Same $baldur $official)))){throw 'Baldur.exe est inconnu : refus de desinstallation.'}
    if($state.startup_splash -or $state.startup_banner){Assert-OwnedSplashImage $state}
    if($state.renderer_config_state -and(Test-Path -LiteralPath $state.renderer_config_state)){& (Join-Path $PSScriptRoot 'bg2hd-config.ps1') -Action Restore -GameRoot $game -CompatibilityManifestPath $CompatibilityManifestPath -StatePath $state.renderer_config_state;if($LASTEXITCODE -ne 0){throw 'Restauration renderer echouee.'}}
    if($state.renderer_files_state){Invoke-Renderer 'Restore'}
    # EEex leaves an override guard which requires InfinityLoader. Keep the
    # verified Steam shim and its BaldurReal target when BG2HD alone is removed;
    # this preserves normal Steam launches without touching the shared EEex install.
    if($state.startup_splash){
        if(-not(Same $baldur $loaderHash)){Publish-Verified $loader $baldur $loaderHash}
        if(Test-Path -LiteralPath $installedImage){Remove-Item -LiteralPath $installedImage}
        if($state.startup_splash.loader_log){Set-LoaderLog '' $state.startup_splash.loader_log}
        $state.startup_splash=$null
    }
    if($state.startup_banner){
        if(Test-Path -LiteralPath $installedImage){Remove-Item -LiteralPath $installedImage}
        Set-LoaderLog '' $bannerLog
        $state.startup_banner=$null
    }
    Set-LoaderIni
    Clear-GpuPreference $state
    Remove-Shortcut $state.shortcut;$state.phase='eeex-retained';$state|Add-Member -Force -NotePropertyName eeex_retained_at -NotePropertyValue ((Get-Date).ToUniversalTime().ToString('o'));Write-AtomicJson $statePath $state
}
function Test-EEexComponentInstalled([int]$Id){
    $log=Join-Path $game 'WeiDU.log'
    if(-not(Test-Path -LiteralPath $log -PathType Leaf)){return $false}
    return (Get-Content -LiteralPath $log -Raw) -match ('(?im)^~EEEX[/\\]EEEX\.TP2~\s*#0\s*#'+$Id+'(?:\s|$)')
}
function Invoke-EEexComponentRemoval([string]$Setup){
    # EEex v1.2.0 only supplies English, Chinese and Spanish WeiDU translations.
    # A French BG2EE installation can therefore have "lang_dir = fr_fr" in
    # weidu.conf, which makes its command-line uninstaller abort before acting.
    # Temporarily select the guaranteed English game TLK, then restore the user's
    # exact WeiDU configuration whether removal succeeds or not.
    $weiduConf=Join-Path $game 'weidu.conf';$hadWeiduConf=Test-Path -LiteralPath $weiduConf -PathType Leaf;$previous=$null
    if($hadWeiduConf){$previous=[IO.File]::ReadAllBytes($weiduConf)}
    try{
        [IO.File]::WriteAllText($weiduConf,"lang_dir = en_US`r`n",[Text.UTF8Encoding]::new($false))
        Push-Location $game
        try{
            foreach($id in @(1,0)){
                if(Test-EEexComponentInstalled $id){& $Setup '--noautoupdate' '--language' '0' '--no-exit-pause' '--force-uninstall-list' "$id"|Out-Null;if($LASTEXITCODE -notin @(0,3)){throw "Desinstallation EEex du composant $id echouee : $LASTEXITCODE"}}
            }
        }finally{Pop-Location}
    }finally{
        if($hadWeiduConf){[IO.File]::WriteAllBytes($weiduConf,$previous)}elseif(Test-Path -LiteralPath $weiduConf){Remove-Item -LiteralPath $weiduConf -Force}
    }
}
function Restore-Vanilla(){
    $state=State;$unfinished=$state -and $state.phase -eq 'vanilla-removal-incomplete'
    # An earlier removal stopped halfway: EEex can be partly gone, and Steam can have repaired Baldur.exe.
    if($unfinished){Assert-Processes}else{Assert-Base}
    if(-not $state -or $state.phase -notin @('eeex-retained','vanilla-removal-incomplete')){throw 'Le retour vanilla complet exige un retrait BG2HD avec conservation EEex prealable.'};if($state.game_root -ne $game){throw 'Etat associe a un autre dossier de jeu.'}
    $official=$compat.target_game.sha256
    $repaired=$unfinished -and (Same $baldur $official)
    if(-not $repaired -and (-not(Same $real $official) -or -not(Test-LoaderCopy $baldur))){throw 'Shim Steam EEex invalide : retour vanilla refuse.'}
    if((Test-Path -LiteralPath $real) -and -not(Same $real $official)){throw 'BaldurReal.exe est inconnu : refus de suppression.'}
    $eeexLeft=@(@(1,0)|Where-Object{Test-EEexComponentInstalled $_}).Count
    $setup=Join-Path $game 'setup-EEex.exe';if($eeexLeft -and -not(Test-Path -LiteralPath $setup -PathType Leaf)){throw 'setup-EEex.exe absent : retour vanilla automatique impossible.'}
    try{
        if($eeexLeft){Invoke-EEexComponentRemoval $setup}
        foreach($id in @(1,0)){if(Test-EEexComponentInstalled $id){throw "Composant EEex $id encore installe apres retrait."}}
        if(-not $repaired){$temp=TempNear $baldur 'vanilla';Copy-Verified $real $temp $official;$old=TempNear $baldur 'eeex-loader';Move-Item -LiteralPath $baldur -Destination $old;Move-Item -LiteralPath $temp -Destination $baldur;Remove-Item -LiteralPath $old}
        if(-not(Same $baldur $official)){throw 'Restauration Baldur.exe vanilla echouee.'};if(Test-Path -LiteralPath $real){Remove-Item -LiteralPath $real}
        $dependencyState=Join-Path $game 'bg2hd/state/dependency-bootstrap.json';if(Test-Path -LiteralPath $dependencyState){Remove-Item -LiteralPath $dependencyState -Force}
        $state.phase='vanilla-restored';$state|Add-Member -Force -NotePropertyName vanilla_restored_at -NotePropertyValue ((Get-Date).ToUniversalTime().ToString('o'));Write-AtomicJson $statePath $state
    }catch{
        $state.phase='vanilla-removal-incomplete';$state|Add-Member -Force -NotePropertyName vanilla_removal_failed_at -NotePropertyValue ((Get-Date).ToUniversalTime().ToString('o'));Write-AtomicJson $statePath $state;throw
    }
}
switch($Action){'Test'{Preflight|ConvertTo-Json -Depth 8;exit 0}'Status'{[ordered]@{mode=Get-Mode;state=State}|ConvertTo-Json -Depth 16;exit 0}'Install'{Install-Or-Repair $false;Set-GpuPreference;exit 0}'Repair'{Install-Or-Repair $true;Set-GpuPreference;exit 0}'Uninstall'{Uninstall;exit 0}'RestoreVanilla'{Restore-Vanilla;exit 0}}
