[CmdletBinding()]
param(
    [Parameter(Mandatory)] [ValidateSet('Apply','Restore')] [string]$Action,
    [Parameter(Mandatory)] [ValidateSet('AR1300','AR1504')] [string]$Area,
    [string]$GameRoot = (Get-Location).Path,
    [switch]$ExistingComponent
)

$ErrorActionPreference = 'Stop'
$game = (Resolve-Path -LiteralPath $GameRoot).Path
$state = Join-Path $game 'bg2hd/state/renderer-config-map-ar1300.json'
$mediaRoot = Join-Path $game 'iee-assets/bridge-transition'
$otherMatte = if ($Area -eq 'AR1504') { 'BRIDGE01-pregraded-2048.alpha' } else { 'AR1504/matte.alpha' }
$otherInstalled = Test-Path -LiteralPath (Join-Path $mediaRoot $otherMatte) -PathType Leaf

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
    $expected = $contract.renderer.ar1504_trap.renderer_sha256
    if (-not $expected) { throw 'Contrat du moteur des transitions absent.' }
    if (-not (Test-Renderer $renderer $expected)) {
        & (Join-Path $PSScriptRoot 'bg2hd-steam.ps1') -Action Install -GameRoot $game
        if ($LASTEXITCODE -ne 0 -or -not (Test-Renderer $renderer $expected)) {
            throw 'Actualisation du moteur des transitions echouee.'
        }
    }
    # Keep the original journal, including the value from before either map was installed.
    if (($otherInstalled -or $ExistingComponent) -and (Test-Path -LiteralPath $state -PathType Leaf)) { return }
} elseif ($otherInstalled) {
    return
}

& (Join-Path $PSScriptRoot 'bg2hd-config.ps1') -Action $Action -GameRoot $game -Owner 'map-ar1300' -StatePath $state
if ($LASTEXITCODE -ne 0) { throw "Configuration des transitions echouee : $Action." }
