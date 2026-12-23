# BG2 HD Visual Project: turns the HD cinematics (WeiDU component 4300) on or off.
# Started by BG2HDOptions.dll when the player changes the setting in the game options menu.
# It waits until the game is closed, runs setup-bg2hd.exe for that component, then checks that
# the other installed components, chitin.key and InfinityEngine-Enhancer.ini are unchanged.
# Only files of this game folder are used. Log: BG2HDOptions-content.log.

$ErrorActionPreference = 'Stop'
$game = $PSScriptRoot
$request = Join-Path $game 'BG2HDOptions-content.request'
$result = Join-Path $game 'BG2HDOptions-content.result'
$lockPath = Join-Path $game 'BG2HDOptions-content.lock'
$trace = Join-Path $game 'BG2HDOptions-content.log'
$ini = Join-Path $game 'InfinityEngine-Enhancer.ini'
$log = Join-Path $game 'WeiDU.log'
$setup = Join-Path $game 'setup-bg2hd.exe'
$id = 4300
$component = '(?im)^~BG2HD[/\\]BG2HD\.TP2~\s*#(\d+)\s*#4300(?:\s|$)'
$openingComponent = '(?im)^~BG2HD[/\\]BG2HD\.TP2~\s*#(\d+)\s*#6000(?:\s|$)'
$core = '(?im)^~BG2HD[/\\]BG2HD\.TP2~\s*#(\d+)\s*#0(?:\s|$)'

function Set-ContentResult([string]$Value) {
    $stage = $result + '.tmp'
    [IO.File]::WriteAllText($stage, $Value, [Text.Encoding]::ASCII)
    if ([IO.File]::Exists($result)) { Publish-ContentFile $stage $result }
    else { [IO.File]::Move($stage, $result) }
}

function Publish-ContentFile([string]$Stage, [string]$Target) {
    $previous = $Target + '.content.previous'
    [IO.File]::Replace($Stage, $Target, $previous)
    [IO.File]::Delete($previous)
}

function Get-GameProcesses {
    Get-Process -Name Baldur,BaldurReal,InfinityLoader,InfinityLoader-Console -ErrorAction SilentlyContinue |
        Where-Object { !$_.Path -or [IO.Path]::GetDirectoryName($_.Path) -ieq $game }
}

function Set-Component([bool]$Enabled, [int]$Language, [int]$ComponentId) {
    $action = if ($Enabled) { '--force-install-list' } else { '--force-uninstall-list' }
    Push-Location -LiteralPath $game
    try {
        & $setup --noautoupdate --skip-at-view --no-exit-pause --language $Language $action $ComponentId 2>&1 |
            Out-File -LiteralPath $trace -Append -Encoding utf8
        if ($LASTEXITCODE -ne 0) { throw "WeiDU returned $LASTEXITCODE ($action)" }
    } finally { Pop-Location }
}

try { $lock = [IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None') }
catch [IO.IOException] { exit 0 }
$gameGuard = $null
$ownsRequest = $false
try {
    if (![IO.File]::Exists($request)) { exit 0 }
    $ownsRequest = $true
    $target = [IO.File]::ReadAllText($request).Trim()
    if ($target -notin @('on', 'off')) { throw 'Invalid cinematics request' }
    if (!(Test-Path -LiteralPath $setup -PathType Leaf)) { throw 'BG2 HD WeiDU setup missing' }
    if (!(Test-Path -LiteralPath (Join-Path $game 'BaldurReal.exe') -PathType Leaf)) { throw 'BG2EE executable missing' }

    # Prevent a new game process from opening the real executable during WeiDU.
    while (!$gameGuard) {
        if (!(Get-GameProcesses)) {
            try { $gameGuard = [IO.File]::Open((Join-Path $game 'BaldurReal.exe'), 'Open', 'Read', 'None') }
            catch [IO.IOException] { }
        }
        if (!$gameGuard) { Start-Sleep -Milliseconds 500 }
    }

    $before = [IO.File]::ReadAllText($log)
    $language = [regex]::Match($before, $core)
    if (!$language.Success) { throw 'BG2 HD Core is not installed' }
    $movieEntry = [regex]::Match($before, $component)
    $installed = $movieEntry.Success
    $enabled = $target -eq 'on'
    if ($installed -ne $enabled) {
        $preferences = [IO.File]::ReadAllBytes($ini)
        $key = (Get-FileHash -LiteralPath (Join-Path $game 'chitin.key')).Hash
        $opening = [regex]::Match($before, $openingComponent)
        $putOpeningBack = !$enabled -and $opening.Success -and $opening.Index -gt $movieEntry.Index
        $order = @($before -split '\r?\n' | Where-Object { $_ -match '^~' -and $_ -notmatch $component -and (!$putOpeningBack -or $_ -notmatch $openingComponent) })
        try {
            if ($putOpeningBack) { Set-Component $false ([int]$opening.Groups[1].Value) 6000 }
            Set-Component $enabled ([int]$language.Groups[1].Value) $id
            if ($putOpeningBack) { Set-Component $true ([int]$opening.Groups[1].Value) 6000 }
            $after = [IO.File]::ReadAllText($log)
            $afterOrder = @($after -split '\r?\n' | Where-Object { $_ -match '^~' -and $_ -notmatch $component -and (!$putOpeningBack -or $_ -notmatch $openingComponent) })
            if ([regex]::IsMatch($after, $component) -ne $enabled -or
                ($order -join "`n") -cne ($afterOrder -join "`n") -or
                $key -ne (Get-FileHash -LiteralPath (Join-Path $game 'chitin.key')).Hash) {
                throw 'WeiDU did not preserve the unrelated installation state'
            }
        } catch {
            if ([regex]::IsMatch([IO.File]::ReadAllText($log), $component) -ne $installed) {
                Set-Component $installed ([int]$language.Groups[1].Value) $id
            }
            if ($putOpeningBack -and ![regex]::IsMatch([IO.File]::ReadAllText($log), $openingComponent)) {
                Set-Component $true ([int]$opening.Groups[1].Value) 6000
            }
            throw
        } finally {
            $afterPreferences = [IO.File]::ReadAllBytes($ini)
            if (($preferences -join ' ') -cne ($afterPreferences -join ' ')) {
                $stage = $ini + '.content.tmp'
                [IO.File]::WriteAllBytes($stage, $preferences)
                Publish-ContentFile $stage $ini
            }
        }
    }
    Set-ContentResult $target
} catch {
    $_ | Out-File -LiteralPath $trace -Append -Encoding utf8
    Set-ContentResult 'error'
} finally {
    if ($gameGuard) { $gameGuard.Dispose() }
    if ($ownsRequest) { [IO.File]::Delete($request) }
    $lock.Dispose()
}
