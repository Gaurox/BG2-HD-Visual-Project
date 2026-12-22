param(
    [Parameter(Mandatory)] [string]$StageRoot,
    [Parameter(Mandatory)] [string]$OfficialEEexPatch
)
$ErrorActionPreference='Stop'
function Require([bool]$Condition,[string]$Message){if(-not $Condition){throw $Message}}
function Hash([string]$Path){(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash}
$stage=(Resolve-Path -LiteralPath $StageRoot).Path
$fixture=Join-Path $stage ('renderer-fixture-'+[guid]::NewGuid().ToString('N'))
$game=Join-Path $fixture 'game'
$stock=Join-Path $game 'EEex/copy/EEex_scripts/EEex_UncapFPS_Patch.lua'
$active=Join-Path $game 'EEex_scripts/EEex_UncapFPS_Patch.lua'
$hover=Join-Path $game 'EEex_scripts/BG2HD_TooltipHover_Patch.lua'
$guard=Join-Path $game 'override/M_IEEE.lua'
$stockHash='8E4D9506DDB1AE2EBE16E34BA07D89BA9E4671FCF6C0CF1946A7849A160FF002'
Require ((Hash $OfficialEEexPatch) -eq $stockHash) 'Official EEex 1.2.0 fixture required.'
foreach($path in @($stock,$active,$guard)){New-Item -ItemType Directory -Path (Split-Path -Parent $path) -Force|Out-Null}
Copy-Item -LiteralPath $OfficialEEexPatch -Destination $stock
Copy-Item -LiteralPath $stock -Destination $active
[IO.File]::WriteAllText($guard,'fixture-original')
$originalGuard=Hash $guard
function Invoke-Renderer([string]$Package,[string]$Action){
    & (Join-Path $Package 'bg2hd/tools/bg2hd-renderer.ps1') -Action $Action -GameRoot $game -RendererManifestPath (Join-Path $Package 'bg2hd/manifests/renderer-bundle.json') -PayloadRoot (Join-Path $Package 'bg2hd/renderer')
    Require ($LASTEXITCODE -eq 0) "Renderer $Action failed."
}
function Assert-Installed {
    Require ((Hash $active) -eq '0B5C59D89F9F06910C717F61C5687DB4E41F24790535121F389F55CCAA82DDFE') 'Wrong generated tooltip patch.'
    Require ((Hash $hover) -eq '4ED0D2A2B68AD98528580292B413C791AFD563914AD24CCBBCE268B1C916CF3F') 'Wrong tooltip helper.'
    Require ((Hash (Join-Path $game 'InfinityEngine-Enhancer.dll')) -eq 'CF386A231D4EEA236B087CE28EB72B9C646C1BA94060397F67E9BC9F6B38A00D') 'Wrong renderer.'
}
function Assert-Restored {
    Require ((Hash $active) -eq $stockHash -and (Hash $stock) -eq $stockHash) 'Original EEex patch not restored.'
    Require ((Hash $guard) -eq $originalGuard -and -not(Test-Path -LiteralPath $hover)) 'Renderer files not restored.'
}
Invoke-Renderer (Join-Path $stage 'parent-r15') Install
Invoke-Renderer $stage Install
Assert-Installed
Invoke-Renderer $stage Install
Assert-Installed
Invoke-Renderer $stage Restore
Assert-Restored
Invoke-Renderer $stage Install
Assert-Installed
Invoke-Renderer $stage Restore
Assert-Restored
[IO.File]::WriteAllText($active,'foreign EEex script')
$rejected=$false
try{Invoke-Renderer $stage Install}catch{$rejected=$true;Write-Output $_.Exception.Message}
Require ($rejected -and [IO.File]::ReadAllText($active) -eq 'foreign EEex script') 'Foreign EEex script was overwritten.'
Write-Output 'R16 renderer clean install, r15 upgrade, idempotency, restore and conflict: PASSED'
