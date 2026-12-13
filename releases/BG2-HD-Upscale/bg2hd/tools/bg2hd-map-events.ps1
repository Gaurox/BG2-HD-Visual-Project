[CmdletBinding()]
param(
    [Parameter(Mandatory)] [ValidateSet('Apply','Restore')] [string]$Action,
    [Parameter(Mandatory)] [ValidateSet('AR0204','AR0408','AR0606','AR0700','AR0703','AR1300','AR1304','AR1504','AR1512','AR1514','AR1607','AR2100','AR2102','AR2800','AR2804','AR2806','AR2900','AR3017','AR3021')] [string]$Area,
    [string]$GameRoot = (Get-Location).Path,
    [switch]$ExistingComponent
)

$ErrorActionPreference = 'Stop'
$game = (Resolve-Path -LiteralPath $GameRoot).Path
$state = Join-Path $game 'bg2hd/state/renderer-config-map-ar1300.json'
$mediaRoot = Join-Path $game 'iee-assets/bridge-transition'
$sharedMedia = @{
    AR0408 = 'ILMATER/jet.bgra'
    AR0703 = 'ILMATER/jet.bgra'
    AR1300 = 'BRIDGE01-pregraded-2048.alpha'
    AR1304 = 'BRIDGE01-pregraded-2048.alpha'
}
$sharedMarker = if ($sharedMedia.ContainsKey($Area)) { Join-Path $mediaRoot $sharedMedia[$Area] }
$mattes = @{
    AR0204 = 'AR0204/matte.alpha'
    AR0606 = 'AR0606/x2/matte.alpha'
    AR0700 = 'AR0700/smoke.alpha'
    AR1300 = 'BRIDGE01-pregraded-2048.alpha'
    AR1607 = 'AR1607/matte.alpha'
    AR1504 = 'AR1504/matte.alpha'
    AR1512 = 'AR1512/matte.alpha'
    AR1514 = 'AR1514/matte.alpha'
    AR2100 = 'AR2100/matte.alpha'
    AR2102 = 'AR2102/matte.alpha'
    AR2804 = 'AR2804/matte.alpha'
    AR2800 = 'AR2800/matte.alpha'
    AR2806 = 'AR2806/matte.alpha'
    AR2900 = 'AR2900/EYE01/matte.alpha'
    AR3017 = 'AR3017/matte.alpha'
    AR3021 = 'AR3021/matte.alpha'
}
$otherInstalled = @($mattes.Keys | Where-Object {
    $_ -ne $Area -and $mattes[$_] -ne $sharedMedia[$Area] -and (Test-Path -LiteralPath (Join-Path $mediaRoot $mattes[$_]) -PathType Leaf)
}).Count -gt 0
$otherSharedInstalled = @($sharedMedia.Keys | Where-Object {
    $_ -ne $Area -and $sharedMedia[$_] -ne $sharedMedia[$Area] -and
        (Test-Path -LiteralPath (Join-Path $mediaRoot $sharedMedia[$_]) -PathType Leaf)
}).Count -gt 0

function Test-Renderer([string]$Path, [string]$Expected) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { return $false }
    $sha = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($Path)
    try { return ([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-','') -eq $Expected }
    finally { $stream.Dispose(); $sha.Dispose() }
}

if ($Action -eq 'Apply') {
    $contract = Get-Content -LiteralPath (Join-Path $PSScriptRoot '../manifests/runtime-compatibility.json') -Raw -Encoding utf8 | ConvertFrom-Json
    $renderer = Join-Path $game 'InfinityEngine-Enhancer.dll'
    $expected = if ($contract.renderer.startup_loading) {
        $contract.renderer.startup_loading.renderer_sha256
    } elseif ($contract.renderer.ar0700_promenade) {
        $contract.renderer.ar0700_promenade.renderer_sha256
    } elseif ($contract.renderer.ar2900_eyes) {
        $contract.renderer.ar2900_eyes.renderer_sha256
    } elseif ($contract.renderer.ar3021_eggs) {
        $contract.renderer.ar3021_eggs.renderer_sha256
    } elseif ($contract.renderer.ar1514_trap) {
        $contract.renderer.ar1514_trap.renderer_sha256
    } elseif ($contract.renderer.ar1512_trap) {
        $contract.renderer.ar1512_trap.renderer_sha256
    } elseif ($contract.renderer.ar2100_shaft) {
        $contract.renderer.ar2100_shaft.renderer_sha256
    } elseif ($contract.renderer.ar2800_gate02) {
        $contract.renderer.ar2800_gate02.renderer_sha256
    } elseif ($contract.renderer.ar3017_glass) {
        $contract.renderer.ar3017_glass.renderer_sha256
    } elseif ($contract.renderer.ar2806_vine) {
        $contract.renderer.ar2806_vine.renderer_sha256
    } else {
        $contract.renderer.ar1504_trap.renderer_sha256
    }
    if (-not $expected) { throw 'Contrat du moteur des transitions absent.' }
    if (-not (Test-Renderer $renderer $expected)) {
        & (Join-Path $PSScriptRoot 'bg2hd-steam.ps1') -Action Install -GameRoot $game
        if ($LASTEXITCODE -ne 0 -or -not (Test-Renderer $renderer $expected)) {
            throw 'Actualisation du moteur des transitions echouee.'
        }
    }
    # Keep the original journal from before the first transition was installed.
    if (($otherInstalled -or $otherSharedInstalled -or $sharedMarker -or $ExistingComponent) -and
        (Test-Path -LiteralPath $state -PathType Leaf)) {
        # WeiDU can restore the old INI while uninstalling, then replay another owner.
        $ini = Join-Path $game 'InfinityEngine-Enhancer.ini'
        if (Select-String -LiteralPath $ini -Pattern '^\s*EnableBridgeTransitionPreview\s*=\s*true\b' -Quiet) { return }
    }
} elseif ($otherInstalled -or $otherSharedInstalled -or
    ($sharedMarker -and (Test-Path -LiteralPath $sharedMarker -PathType Leaf))) {
    return
}

& (Join-Path $PSScriptRoot 'bg2hd-config.ps1') -Action $Action -GameRoot $game -Owner 'map-ar1300' -StatePath $state
if ($LASTEXITCODE -ne 0) { throw "Configuration des transitions echouee : $Action." }
