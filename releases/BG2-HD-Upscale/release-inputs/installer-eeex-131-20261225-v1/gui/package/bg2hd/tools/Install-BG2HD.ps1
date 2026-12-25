[CmdletBinding()]
param(
    [ValidateSet('Install', 'Inspect', 'InspectUninstall', 'Uninstall')]
    [string]$Action = 'Install',
    [string]$GameRoot,
    [string]$UiLanguage,
    [string]$EEexInstallerPath,
    [switch]$DownloadEEex,
    [switch]$NonInteractive,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$WeiDUArguments,
    [string]$GuiPackageRoot,
    [string]$GuiRequestPath,
    [ValidateSet('keep-eeex', 'full-vanilla')]
    [string]$GuiUninstallMode
)

$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'bg2hd-install-selection.ps1')

$localePath = Join-Path $PSScriptRoot 'bg2hd-locales.txt'
$script:messages = @{}
$script:availableLocales = @('en_US')
$script:uiLocale = 'en_US'
if (Test-Path -LiteralPath $localePath -PathType Leaf) {
    $lines = [IO.File]::ReadAllLines($localePath, [Text.Encoding]::UTF8)
    $script:availableLocales = @($lines[0].Split('|') | Select-Object -Skip 1)
    foreach ($line in $lines | Select-Object -Skip 1) {
        if ($line) {
            $cells = $line.Split('|')
            $script:messages[$cells[0]] = @($cells | Select-Object -Skip 1)
        }
    }
}
$uiPreferencePath = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'BG2HD/InterfaceLanguage.txt'

function Get-BG2HDLocale([string]$Code) {
    if (!$Code) { return }
    $normal = $Code.Replace('-', '_')
    $exact = $script:availableLocales | Where-Object { $_ -eq $normal } | Select-Object -First 1
    if ($exact) { return $exact }
    $script:availableLocales | Where-Object { $_.Split('_')[0] -eq $normal.Split('_')[0] } | Select-Object -First 1
}

function Get-BG2HDText([string]$Key, [string]$Fallback) {
    if ($script:messages.ContainsKey($Key)) {
        return $script:messages[$Key][[array]::IndexOf($script:availableLocales, $script:uiLocale)]
    }
    if ($Fallback) { return $Fallback }
    return $Key
}

function Set-BG2HDLanguageInteractively {
    Write-Host "0. $(Get-BG2HDText automatic 'Automatic')"
    for ($i = 0; $i -lt $script:availableLocales.Count; $i++) {
        Write-Host "$($i + 1). $($script:messages['native'][$i])"
    }
    $number = 0
    if ([int]::TryParse((Read-Host (Get-BG2HDText choice 'Your choice')), [ref]$number) -and
        $number -ge 0 -and $number -le $script:availableLocales.Count) {
        $selected = if ($number -eq 0) { 'auto' } else { $script:availableLocales[$number - 1] }
        $script:uiLocale = if ($number -eq 0) { $script:autoLocale } else { $selected }
        try {
            [IO.Directory]::CreateDirectory((Split-Path -Parent $uiPreferencePath)) | Out-Null
            [IO.File]::WriteAllText($uiPreferencePath, $selected)
        } catch { Write-Warning $_.Exception.Message }
    }
}

function Require([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Resolve-Absolute([string]$Path) {
    $resolved = (Resolve-Path -LiteralPath $Path -ErrorAction Stop).ProviderPath
    $fullPath = [IO.Path]::GetFullPath($resolved)
    if ($fullPath -eq [IO.Path]::GetPathRoot($fullPath)) { return $fullPath }
    return $fullPath.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
}

function Get-Hash([string]$Path) {
    $stream = [IO.File]::OpenRead($Path)
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        return ([BitConverter]::ToString($sha.ComputeHash($stream))).Replace('-', '')
    } finally {
        $sha.Dispose()
        $stream.Dispose()
    }
}

function Read-Json([string]$Path) {
    return Get-Content -LiteralPath $Path -Raw -Encoding utf8 | ConvertFrom-Json
}

function Write-GuiProgress([string]$Stage, [string]$Data = '') {
    if ($GuiRequestPath -or ($NonInteractive -and $GuiPackageRoot -and $GuiUninstallMode)) {
        Write-Host "@@BG2HD|$Stage|$Data"
    }
}

function Get-GameLanguage([string]$Root) {
    $path = Join-Path $Root 'weidu.conf'
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $config = Get-Content -LiteralPath $path -Raw -Encoding utf8
        if ($config -match '(?im)^\s*lang_dir\s*=\s*([a-z]{2}_[a-z]{2})\s*$' -and
            (Test-Path -LiteralPath (Join-Path $Root "lang/$($Matches[1])/dialog.tlk") -PathType Leaf)) {
            return $Matches[1]
        }
    }
}

function Get-BG2HDGameProfilePath([string]$Root) {
    $documents = [Environment]::GetFolderPath('MyDocuments')
    if (!$documents) { return }
    # EET renames the game, hence its own profile folder.
    $name = if ($Root -and (Test-Path -LiteralPath (Join-Path $Root 'override/EET.flag') -PathType Leaf)) {
        "Baldur's Gate - Enhanced Edition Trilogy"
    } else {
        "Baldur's Gate II - Enhanced Edition"
    }
    Join-Path $documents "$name/Baldur.lua"
}

function Initialize-BG2HDWindowProfile([string]$Profile) {
    if (-not $Profile -or (Test-Path -LiteralPath $Profile)) { return }
    $directory = Split-Path -Parent $Profile
    [void][IO.Directory]::CreateDirectory($directory)
    $temporary = Join-Path $directory ('.bg2hd-window-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    try {
        [IO.File]::WriteAllText($temporary, "SetPrivateProfileString('Window','Full Screen','1')`r`n", [Text.UTF8Encoding]::new($false))
        # Move without replacement, including when Steam Cloud creates the profile concurrently.
        [IO.File]::Move($temporary, $Profile)
    } catch [IO.IOException] {
        if (-not [IO.File]::Exists($Profile)) { throw }
    } finally {
        [IO.File]::Delete($temporary)
    }
}

function Get-GameProfileLanguage([string]$Root) {
    $profile = Get-BG2HDGameProfilePath $Root
    if (-not $profile) { return }
    if (Test-Path -LiteralPath $profile -PathType Leaf) {
        $config = Get-Content -LiteralPath $profile -Raw -Encoding utf8 -ErrorAction SilentlyContinue
        if ($config -match "(?m)^\s*SetPrivateProfileString\(\s*['""]Language['""]\s*,\s*['""]Text['""]\s*,\s*['""]([a-z]{2}_[a-z]{2})['""]\s*\)" -and
            (Test-Path -LiteralPath (Join-Path $Root "lang/$($Matches[1])/dialog.tlk") -PathType Leaf)) {
            return $Matches[1]
        }
    }
}

function Get-DependencyStatePath([string]$Root) {
    return Join-Path $Root 'bg2hd\state\dependency-bootstrap.json'
}

function Get-EEexOrigin([string]$Root) {
    $path = Get-DependencyStatePath $Root
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { return 'unknown' }
    try {
        $state = Read-Json $path
        if ($state.eeex_origin -in @('bg2hd-bootstrap', 'pre-existing', 'unknown')) { return [string]$state.eeex_origin }
    } catch { }
    return 'unknown'
}

function Set-EEexOrigin([string]$Root, [ValidateSet('bg2hd-bootstrap', 'pre-existing', 'unknown')][string]$Origin) {
    $path = Get-DependencyStatePath $Root
    $directory = Split-Path -Parent $path
    New-Item -ItemType Directory -Path $directory -Force | Out-Null
    $temporary = Join-Path $directory ('.dependency-bootstrap.' + [Guid]::NewGuid().ToString('N') + '.tmp')
    $state = [ordered]@{
        schema_version = 1
        eeex_origin = $Origin
        recorded_at = (Get-Date).ToUniversalTime().ToString('o')
    }
    try {
        [IO.File]::WriteAllText($temporary, ($state | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
        Move-Item -LiteralPath $temporary -Destination $path -Force
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
    }
}

function Test-SameFile([string]$Path, [object]$Expected) {
    return (Test-Path -LiteralPath $Path -PathType Leaf) -and (Get-Item -LiteralPath $Path).Length -eq $Expected.bytes -and (Get-Hash $Path) -eq $Expected.sha256
}

function Assert-ClosedProcesses([string]$Root) {
    $separator = [IO.Path]::DirectorySeparatorChar
    $normalizedRoot = $Root.TrimEnd($separator) + $separator
    foreach ($name in @('Baldur', 'BaldurReal', 'InfinityLoader')) {
        foreach ($process in @(Get-Process -Name $name -ErrorAction SilentlyContinue)) {
            try {
                if ($process.Path -and [IO.Path]::GetFullPath($process.Path).StartsWith($normalizedRoot, [StringComparison]::OrdinalIgnoreCase)) {
                    throw "Processus ouvert dans le dossier de jeu : $name ($($process.Id))."
                }
            } catch {
                if ($_.Exception.Message -like 'Processus ouvert*') { throw }
            }
        }
    }
}

function Get-VisualCxxState() {
    $runtime = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue
    return [bool]($runtime -and $runtime.Installed -eq 1)
}

function Get-GameState([string]$Root) {
    $baldur = Join-Path $Root 'Baldur.exe'
    $real = Join-Path $Root 'BaldurReal.exe'
    $loader = Join-Path $Root 'InfinityLoader.exe'
    Require (Test-Path -LiteralPath (Join-Path $Root 'chitin.key') -PathType Leaf) 'chitin.key absent : ce dossier n est pas une installation BG2EE.'
    Require (Test-Path -LiteralPath $baldur -PathType Leaf) 'Baldur.exe absent.'
    $official = $runtime.target_game
    # Baldur.exe can be a copy of the loader of any accepted EEex: EEex can be updated after BG2 HD.
    $loaders = @($script:eeexVersions | ForEach-Object { $_.exact_files } | Where-Object { $_.path -eq 'InfinityLoader.exe' })
    Require ($loaders.Count -eq $script:eeexVersions.Count) 'Contrat InfinityLoader absent du runtime.'
    $loaderCopy = [bool]@($loaders | Where-Object { Test-SameFile $baldur $_ }).Count
    $launcherState = Join-Path $Root 'bg2hd\state\steam-launcher.json'
    # A full removal stopped after EEex was gone: Baldur.exe is still the loader. It can be finished or reinstalled over.
    if ((Test-SameFile $real $official) -and $loaderCopy -and
        -not (Test-Path -LiteralPath $loader) -and (Test-Path -LiteralPath $launcherState -PathType Leaf)) {
        $stopped = Read-Json $launcherState
        if ($stopped.phase -eq 'vanilla-removal-incomplete' -and $stopped.game_root -eq $Root) { return 'vanilla-removal-incomplete' }
    }
    # The EEex check itself names a missing or unknown InfinityLoader.exe.
    if (Test-SameFile $real $official) {
        if ($loaderCopy) { return 'bg2hd-steam-shim-installed' }
        if (Test-Path -LiteralPath $launcherState -PathType Leaf) {
            $installed = Read-Json $launcherState
            if ($installed.phase -eq 'installed' -and $installed.game_root -eq $Root -and
                $installed.startup_splash -and (Test-SameFile $baldur $installed.startup_splash.launcher)) {
                return 'bg2hd-steam-shim-installed'
            }
        }
    }
    if ((Test-SameFile $real $official) -and (Test-SameFile $baldur $official) -and (Test-Path -LiteralPath $launcherState -PathType Leaf)) { return 'steam-repaired-bg2hd' }
    if ((Test-SameFile $baldur $official) -and -not (Test-Path -LiteralPath $real)) { return 'clean-steam' }
    throw (Get-BG2HDText unsupportedGame 'Unsupported BG2EE executables.')
}

function Assert-FutureSaveCompatibility([string]$Root, [switch]$Installed) {
    $saveContract = $runtime.save_compatibility_contract
    Require ($saveContract.scope -eq 'future-save-chains-from-vanilla-compatible-state') 'Contrat de compatibilite des futures sauvegardes absent.'
    Require ($saveContract.eeex_extra_creature_marshalling -eq 'disabled') 'La neutralite des sauvegardes EEex n est pas activee dans le contrat.'
    Require ($saveContract.forbidden_signature -eq 'X-BIV1.0') 'Signature de sauvegarde interdite inattendue.'

    $rendererManifest = Read-Json (Join-Path $packageRoot 'manifests\renderer-bundle.json')
    $guardRecord = @($rendererManifest.files | Where-Object { $_.path -eq 'override/M_IEEE.lua' })
    Require ($guardRecord.Count -eq 1) 'M_IEEE.lua absent du manifeste renderer.'
    $guardPath = if ($Installed) { Join-Path $Root 'override\M_IEEE.lua' } else { Join-Path $packageRoot 'renderer\override\M_IEEE.lua' }
    Require (Test-SameFile $guardPath $guardRecord[0]) "Garde de compatibilite des sauvegardes absent ou modifie : $guardPath"
    $guardText = Get-Content -LiteralPath $guardPath -Raw -Encoding utf8
    Require ($guardText -match '(?m)^\s*EEex_Debug_DisableExtraCreatureMarshalling\s*=\s*true\s*$') 'Le garde-fou EEex des sauvegardes n est pas active.'
}

function Get-WeiDUComponentCount([string]$Root) {
    $log = Join-Path $Root $contract.eeex.detection.weidu_log
    if (-not (Test-Path -LiteralPath $log -PathType Leaf)) { return 0 }
    $text = Get-Content -LiteralPath $log -Raw -Encoding utf8
    $count = 0
    foreach ($component in $contract.eeex.installation.required_weidu_components) {
        # Only an active WeiDU line starts with ~TP2~. Commented
        # "Recently Uninstalled" history must not count as installed.
        $needle = '(?im)^~' + [regex]::Escape($component.tp2).Replace('/', '[/\\]') + '~\s*#0\s*#' + $component.id + '(?:\s|$)'
        if ($text -match $needle) { $count++ }
    }
    return $count
}

function Select-EEexVersion([string]$Root) {
    # Versions are never mixed: every check uses the accepted version that matches most files, the default one otherwise.
    $best = $null
    $bestCount = 0
    foreach ($version in $script:eeexVersions) {
        $count = @($version.exact_files | Where-Object { Test-SameFile (Join-Path $Root $_.path) $_ }).Count
        if (-not $best -or $count -gt $bestCount) {
            $best = $version
            $bestCount = $count
        }
    }
    $contract.eeex.required_version = $best.version
    $contract.eeex.official_release = $best.official_release
    $contract.eeex.detection.exact_files = $best.exact_files
}

function Get-EEexIssues([string]$Root) {
    # What is missing or changed, and whether EEex can be reinstalled without disturbing another mod.
    $detection = $contract.eeex.detection
    $missing = @(@($detection.required_paths) + @($detection.exact_files | ForEach-Object { [string]$_.path }) |
        Select-Object -Unique | Where-Object { -not (Test-Path -LiteralPath (Join-Path $Root $_)) })
    $changed = @($detection.exact_files | Where-Object {
        (Test-Path -LiteralPath (Join-Path $Root $_.path)) -and -not (Test-SameFile (Join-Path $Root $_.path) $_)
    } | ForEach-Object { [string]$_.path })
    $log = Join-Path $Root $detection.weidu_log
    $active = @(if (Test-Path -LiteralPath $log -PathType Leaf) { [IO.File]::ReadAllLines($log) | Where-Object { $_ -match '^~' } })
    $eeexSeen = $false
    $othersAfter = $false
    foreach ($line in $active) {
        if ($line -match '(?i)^~EEEX[/\\]EEEX\.TP2~') { $eeexSeen = $true } elseif ($eeexSeen) { $othersAfter = $true }
    }
    foreach ($component in $contract.eeex.installation.required_weidu_components) {
        $needle = '(?i)^~' + [regex]::Escape($component.tp2).Replace('/', '[/\\]') + '~\s*#0\s*#' + $component.id + '(?:\s|$)'
        if (-not ($active -match $needle)) { $missing += "$($detection.weidu_log): $($component.name)" }
    }
    # WeiDU would remove and reinstall every mod listed after EEex.
    return [pscustomobject]@{ missing = @($missing); changed = $changed; others_after = $othersAfter; repairable = ($changed.Count -eq 0 -and -not $othersAfter) }
}

function Get-EEexProblemText([object]$Issues) {
    if ($Issues.changed.Count) {
        $parts = @((Get-BG2HDText eeexMismatch 'BG2 HD needs EEex {0}. Uninstall EEex with setup-EEex.exe, then check again.') -f $script:eeexAccepted)
        if ($Issues.others_after) { $parts += Get-BG2HDText eeexMismatchMods 'Other mods were installed after EEex. Back up the game folder first.' }
        $parts += (Get-BG2HDText eeexMismatchNext 'BG2 HD will then install EEex {0} automatically.') -f $script:eeexVersions[0].version
        return "$($parts -join ' ') ($($Issues.changed -join ', '))"
    }
    $advice = if ($Issues.repairable) { Get-BG2HDText eeexRepair 'Incomplete installation. BG2 HD can repair it.' }
        else { Get-BG2HDText eeexBlocked 'Incomplete installation, with other mods installed after EEex.' }
    return "$advice $((Get-BG2HDText eeexMissing 'Missing: {0}') -f ($Issues.missing -join ', '))"
}

function Get-EEexState([string]$Root) {
    Select-EEexVersion $Root
    $requiredComponentCount = @($contract.eeex.installation.required_weidu_components).Count
    $componentCount = Get-WeiDUComponentCount $Root
    $inactiveResidueCount = @($contract.eeex.detection.inactive_residue_paths | Where-Object { Test-Path -LiteralPath (Join-Path $Root $_) }).Count
    $runtimePaths = @($contract.eeex.detection.exact_files | ForEach-Object { [string]$_.path }) + @($contract.eeex.detection.mutable_runtime_files) + @('InfinityLoader.ini')
    $runtimePresent = @($runtimePaths | Select-Object -Unique | Where-Object { Test-Path -LiteralPath (Join-Path $Root $_) }).Count
    $knownSignalCount = $componentCount + $inactiveResidueCount + $runtimePresent
    if ($knownSignalCount -eq 0) { return 'absent' }

    # A normal WeiDU uninstall removes every active component and runtime file,
    # but deliberately leaves the mod sources and setup-EEex.exe in the game
    # directory. This is a safe reinstallable state, not a damaged install.
    if ($componentCount -eq 0 -and $runtimePresent -eq 0 -and $inactiveResidueCount -eq $contract.eeex.detection.inactive_residue_paths.Count) {
        return 'inactive'
    }

    $pathsPresent = @($contract.eeex.detection.required_paths | Where-Object { Test-Path -LiteralPath (Join-Path $Root $_) }).Count
    $filesPresent = @($contract.eeex.detection.exact_files | Where-Object { Test-Path -LiteralPath (Join-Path $Root $_.path) }).Count
    if ($pathsPresent -ne $contract.eeex.detection.required_paths.Count -or $filesPresent -ne $contract.eeex.detection.exact_files.Count -or $componentCount -ne $requiredComponentCount) {
        # Files from another EEex version are never repaired over.
        if (@((Get-EEexIssues $Root).changed).Count) { return 'unknown_or_changed' }
        return 'partial'
    }
    foreach ($file in $contract.eeex.detection.exact_files) {
        if (-not (Test-SameFile (Join-Path $Root $file.path) $file)) { return 'unknown_or_changed' }
    }
    return 'compatible'
}

function Assert-Archive([string]$Path) {
    $archive = Resolve-Absolute $Path
    # A repair keeps the version already there; otherwise any accepted one will do.
    $versions = @($script:eeexVersions | Where-Object { $eeexState -ne 'partial' -or $_.version -eq $contract.eeex.required_version })
    # Browsers rename repeated downloads: only the size and the hash identify the official file.
    Require ([bool]@($versions | Where-Object { Test-SameFile $archive $_.official_release }).Count) (
        (Get-BG2HDText eeexFile 'This file is not the official EEex {0} installer.') -f (@($versions | ForEach-Object { $_.version }) -join ' / '))
    return $archive
}

function Confirm([string]$Prompt) {
    if ($NonInteractive) { throw 'Consentement interactif requis.' }
    $answer = Read-Host "$Prompt [$(Get-BG2HDText yesNo '1 = Yes, 0 = No')]"
    return $answer -match '^(?i:1|o|oui|y|yes)$'
}

function Get-OfficialEEexArchive() {
    if ($EEexInstallerPath) {
        if (-not $NonInteractive -and -not (Confirm (Get-BG2HDText eeexInstaller 'Official EEex installer'))) { throw (Get-BG2HDText cancel 'Cancel') }
        return [pscustomobject]@{ path = (Assert-Archive $EEexInstallerPath); temporary = $false }
    }
    if (-not $DownloadEEex) {
        if ($NonInteractive) { throw 'EEex doit etre installe ou reactive : fournir -EEexInstallerPath ou -DownloadEEex.' }
        if ($eeexState -ne 'partial') { Write-Host "EEex - $(Get-BG2HDText eeexAbsent 'Not installed')" }
        Write-Host "1. $(Get-BG2HDText download 'Download')"
        Write-Host "2. $(Get-BG2HDText browse 'Browse')"
        Write-Host "A. $(Get-BG2HDText cancel 'Cancel')"
        $choice = Read-Host (Get-BG2HDText choice 'Your choice')
        if ($choice -match '^(?i:2|l|local)$') {
            $localPath = Read-Host (Get-BG2HDText eeexInstaller 'Official EEex installer')
            $script:EEexInstallerPath = $localPath
            return Get-OfficialEEexArchive
        }
        if ($choice -notmatch '^(?i:1|t|telecharger|download|d)$') { throw (Get-BG2HDText cancel 'Cancel') }
    }
    if (-not $NonInteractive -and -not (Confirm ((Get-BG2HDText eeexPrompt 'Download the official EEex {0} installer?') -f $contract.eeex.required_version))) { throw (Get-BG2HDText cancel 'Cancel') }
    $temporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ('BG2HD-EEex-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $temporaryRoot -Force | Out-Null
    $archive = Join-Path $temporaryRoot $contract.eeex.official_release.filename
    try {
        try { Invoke-WebRequest -Uri $contract.eeex.official_release.asset_url -OutFile $archive -UseBasicParsing }
        catch { throw "$(Get-BG2HDText eeexDownloadFailed 'EEex could not be downloaded.') $($_.Exception.Message)" }
        return [pscustomobject]@{ path = (Assert-Archive $archive); temporary = $true; directory = $temporaryRoot }
    } catch {
        if (Test-Path -LiteralPath $temporaryRoot) { Remove-Item -LiteralPath $temporaryRoot -Recurse -Force }
        throw
    }
}

function Install-EEex([object]$Archive, [string]$Language) {
    Require ($Language -match '^[a-z]{2}_[a-z]{2}$') (Get-BG2HDText invalidLanguage 'Specify an installed game language.')
    Write-GuiProgress 'eeex-install'
    Write-Host (Get-BG2HDText eeexHow 'EEex is installed automatically. Its window closes by itself.')
    # Official self-extractor: -d is the game folder, -sp hands the answers to setup-EEex.exe.
    # Components 0 and 1 are the "Minimal" selection. The EEex window stays visible.
    $ids = @($contract.eeex.installation.required_weidu_components | ForEach-Object { [int]$_.id }) -join ' '
    $answers = "--noautoupdate --no-exit-pause --use-lang $Language --language 0 --force-install-list $ids"
    $start = @{ FilePath = $Archive.path; ArgumentList = "-s `"-d$game`" `"-sp$answers`""
        WorkingDirectory = (Split-Path -Parent $Archive.path); Wait = $true; PassThru = $true }
    if ($GuiRequestPath) { $start.WindowStyle = 'Normal' }
    $process = Start-Process @start
    $after = Get-EEexState $game
    if ($process.ExitCode -ne 0 -or $after -ne 'compatible') {
        $detail = if ($after -in @('compatible', 'absent', 'inactive')) { '' } else { Get-EEexProblemText (Get-EEexIssues $game) }
        throw "$(Get-BG2HDText eeexFailed 'EEex could not be installed. See SETUP-EEEX.DEBUG in the game folder.') ($($process.ExitCode), $after) $detail"
    }
}

function Get-BG2HDLegacyAnimationMigration([string]$Log, [int[]]$Selected) {
    $installed = @(Get-BG2HDInstalledEntries $Log | ForEach-Object { [int]$_.Groups[2].Value })
    if ($installed.Count -eq 0) { return }
    $runtime = Read-Json (Join-Path $packageRoot 'manifests/runtime-compatibility.json')
    foreach ($event in $runtime.renderer.PSObject.Properties.Value) {
        if ($null -eq $event -or -not $event.PSObject.Properties['legacy_map_component_id']) { continue }
        $map = [int]$event.legacy_map_component_id
        if ($map -notin $installed -or [int]$event.component_id -notin $Selected) { continue }
        # WeiDU's uninstall inventory records the owner even when installed media is missing.
        $inventory = Join-Path $packageRoot "backup/$map/UNINSTALL.$map"
        $prefix = "iee-assets/bridge-transition/$($event.area)/"
        if ((Test-Path -LiteralPath $inventory -PathType Leaf) -and
            ([IO.File]::ReadAllLines($inventory) | Where-Object {
                $_.Replace('\', '/').StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)
            })) {
            $map
            [int]$event.component_id
        }
    }
}

function Start-BG2HDWeiDU([hashtable]$Selection) {
    $gamePackageRoot = Resolve-Absolute (Join-Path $packageRoot '..')
    Require ($gamePackageRoot -eq $game) 'Le paquet BG2 HD Visual Project doit etre extrait a la racine du jeu avant l installation.'
    $setup = Join-Path $game 'setup-bg2hd.exe'
    Require (Test-Path -LiteralPath $setup -PathType Leaf) 'setup-bg2hd.exe absent de la racine du jeu.'
    Push-Location -LiteralPath $game
    try {
        if ($Selection -and $Selection.ContainsKey('ids')) {
            $log = Join-Path $game $contract.eeex.detection.weidu_log
            $pending = @(Get-BG2HDPendingComponents $log $Selection.ids)
            if ($runtime.core_integrity -and 0 -in $Selection.ids -and
                -not (Test-BG2HDAssetHashes $runtime.core_integrity.core_files)) {
                $pending = @(($pending + 0) | Sort-Object -Unique)
            }
            $migration = @(Get-BG2HDLegacyAnimationMigration $log $Selection.ids)
            if ($migration.Count -gt 0) {
                Write-Host 'Transfert des animations deja installees vers leurs propres composants.'
                $pending = @(($pending + $migration) | Sort-Object -Unique)
            }
            if ($pending.Count -gt 0) {
                $arguments = @('--skip-at-view', '--no-exit-pause')
                $manifests = Join-Path $packageRoot 'manifests'
                if ($GuiRequestPath) {
                    $language = Read-BG2HDInstallLanguage $log $manifests $Selection.game_language -Automatic
                    $arguments += '--noautoupdate'
                    if (-not (Get-GameLanguage $game)) {
                        $arguments += @('--use-lang', $Selection.game_language)
                    }
                    Write-GuiProgress 'weidu' ([string]$pending.Count)
                } else {
                    $language = Read-BG2HDInstallLanguage $log $manifests $script:preferredGameLanguage
                    if (-not (Get-GameLanguage $game) -and $script:preferredGameLanguage) {
                        $arguments += @('--use-lang', $script:preferredGameLanguage)
                    }
                }
                & $setup @arguments --language $language --force-install-list @pending
                if ($LASTEXITCODE -ne 0) { throw "WeiDU BG2 HD Visual Project termine avec le code $LASTEXITCODE." }
                $remaining = @(Get-BG2HDPendingComponents $log $pending)
                Require ($remaining.Count -eq 0) "Installation incomplete. Composants manquants ($($remaining -join ', '))."
            } else {
                Write-Host 'Les composants selectionnes sont deja installes.'
            }
        } else {
            & $setup @WeiDUArguments
            if ($LASTEXITCODE -ne 0) { throw "WeiDU BG2 HD Visual Project termine avec le code $LASTEXITCODE." }
        }
        Update-BG2HDAR1300Bridge $setup
        Update-BG2HDAR1504Trap $setup
        Update-BG2HDAR2806Vine $setup
        Update-BG2HDMapEvent $setup 'ar0606_kalah' 'fin de l illusion de Kalah'
        Update-BG2HDMapEvent $setup 'ar0700_promenade' 'effondrement de la Promenade'
        Update-BG2HDMapEvent $setup 'ar1607_shipwreck' 'naufrage de Saemon'
        Update-BG2HDMapEvent $setup 'ar2102_adalon' "metamorphose d'Adalon" 'override/CUT44C.BCS'
        Update-BG2HDMapEvent $setup 'ar3017_glass' 'cloche de Carston'
        Update-BG2HDMapEvent $setup 'ar2800_gate02' 'grille de Suldanessellar'
        Update-BG2HDMapEvent $setup 'ar2804_basin' 'bassin de Suldanessellar'
        Update-BG2HDMapEvent $setup 'ar2100_shaft' 'puits de l Ombre-Terre' 'override/AR2100.BCS'
        Update-BG2HDMapEvent $setup 'ar1512_trap' 'blocs pieges de Spellhold' 'override/PPCRUS1.BCS'
        Update-BG2HDMapEvent $setup 'ar1514_trap' 'mur mobile de Spellhold'
        Update-BG2HDMapEvent $setup 'ar3021_eggs' 'capsules illithids de la Tour de Garde' 'override/AR3021.BCS'
        Update-BG2HDMapEvent $setup 'ar2900_eyes' 'yeux de la porte de l Abime'
        Update-BG2HDMapEvent $setup 'ar0204_bridge' 'pont de l Oeil Aveugle'
        Update-BG2HDLoadingComponents $setup
        Update-BG2HDMapOpeningOrder $setup
    } finally {
        Pop-Location
    }
}

function Update-BG2HDAR1300Bridge([string]$Setup) {
    $runtime = Read-Json (Join-Path $packageRoot 'manifests/runtime-compatibility.json')
    $bridge = $runtime.renderer.ar1300_bridge
    if (-not $bridge) { return }
    $log = Join-Path $game $contract.eeex.detection.weidu_log
    $component = [int]$bridge.component_id
    $installed = @(Get-BG2HDInstalledEntries $log | Where-Object { [int]$_.Groups[2].Value -eq $component })
    if ($installed.Count -eq 0) { return }

    $renderer = Join-Path $game 'InfinityEngine-Enhancer.dll'
    if (-not (Test-Path -LiteralPath $renderer -PathType Leaf) -or (Get-Hash $renderer) -ne $bridge.renderer_sha256) {
        & (Join-Path $PSScriptRoot 'bg2hd-steam.ps1') -Action Install -GameRoot $game
        if ($LASTEXITCODE -ne 0 -or (Get-Hash $renderer) -ne $bridge.renderer_sha256) {
            throw 'Actualisation du moteur pour le pont-levis AR1300 echouee.'
        }
    }
    $state = Join-Path $game 'bg2hd/state/renderer-config-map-ar1300.json'
    $matte = Join-Path $game 'iee-assets/bridge-transition/BRIDGE01-pregraded-2048.alpha'
    $bridgeMediaMatch = {
        -not $bridge.PSObject.Properties['media_sha256'] -or
            (Test-BG2HDMapEventAssets $bridge '' 'iee-assets/bridge-transition')
    }
    if ((Test-Path -LiteralPath $state -PathType Leaf) -and (Test-Path -LiteralPath $matte -PathType Leaf) -and
        (Get-Hash $matte) -eq $bridge.matte_sha256 -and (& $bridgeMediaMatch)) { return }

    Write-GuiProgress 'refresh'
    Write-Host 'Actualisation du pont-levis de la forteresse de Arnise (AR1300).'
    & $Setup --language $installed[0].Groups[1].Value --skip-at-view --no-exit-pause --noautoupdate --force-install-list $component
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $state -PathType Leaf) -or
        -not (Test-Path -LiteralPath $matte -PathType Leaf) -or
        (Get-Hash $matte) -ne $bridge.matte_sha256 -or -not (& $bridgeMediaMatch)) {
        throw 'Actualisation du pont-levis AR1300 echouee.'
    }
}

function Test-BG2HDAssetHashes([object]$Hashes, [string]$Directory = $game) {
    foreach ($asset in $Hashes.PSObject.Properties) {
        $path = Join-Path $Directory $asset.Name
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Hash $path) -ne $asset.Value) {
            return $false
        }
    }
    return $true
}

function Test-BG2HDMapEventAssets([object]$Event, [string]$RequiredFile, [string]$MediaRoot = "iee-assets/bridge-transition/$($Event.area)") {
    if (-not (Test-BG2HDAssetHashes $Event.media_sha256 (Join-Path $game $MediaRoot)) -or
        -not (Test-BG2HDAssetHashes $Event.asset_sha256)) { return $false }
    foreach ($marker in $Event.script_markers.PSObject.Properties) {
        $path = Join-Path $game $marker.Name
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
            [IO.File]::ReadAllText($path).IndexOf($marker.Value, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
            return $false
        }
    }
    if (-not $RequiredFile) { return $true }
    $script = Join-Path $game $RequiredFile
    if (-not (Test-Path -LiteralPath $script -PathType Leaf)) { return $false }
    if ($Event.PSObject.Properties['stock_patch_sha256']) {
        return ([regex]::Matches([IO.File]::ReadAllText($script), 'AR2102HDADALON').Count -eq 2)
    }
    return $true
}

function Update-BG2HDAR1504Trap([string]$Setup) {
    Update-BG2HDMapEvent $Setup 'ar1504_trap' 'mur piege de Spellhold' 'override/AR1504.BCS'
}

function Update-BG2HDAR2806Vine([string]$Setup) {
    Update-BG2HDMapEvent $Setup 'ar2806_vine' "branche-pont de l'Arbre de Vie"
}

function Update-BG2HDMapEvent([string]$Setup, [string]$Key, [string]$Name, [string]$RequiredFile) {
    $event = (Read-Json (Join-Path $packageRoot 'manifests/runtime-compatibility.json')).renderer.$Key
    if (-not $event) { return }
    $log = Join-Path $game $contract.eeex.detection.weidu_log
    $component = [int]$event.component_id
    $installed = @(Get-BG2HDInstalledEntries $log | Where-Object { [int]$_.Groups[2].Value -eq $component })
    if ($installed.Count -eq 0) { return }

    if (Test-BG2HDMapEventAssets $event $RequiredFile) {
        $eventConfig = Join-Path $packageRoot 'tools/bg2hd-map-events.ps1'
        & $eventConfig -Action Apply -Area $event.area -GameRoot $game -ExistingComponent
        return
    }
    Write-GuiProgress 'refresh'
    Write-Host "Actualisation $Name ($($event.area))."
    & $Setup --language $installed[0].Groups[1].Value --skip-at-view --no-exit-pause --noautoupdate --force-install-list $component
    if ($LASTEXITCODE -ne 0 -or -not (Test-BG2HDMapEventAssets $event $RequiredFile)) {
        throw "Actualisation $Name ($($event.area)) echouee."
    }
}

function Update-BG2HDLoadingComponents([string]$Setup) {
    $runtime = Read-Json (Join-Path $packageRoot 'manifests/runtime-compatibility.json')
    $log = Join-Path $game $contract.eeex.detection.weidu_log
    foreach ($target in $runtime.renderer.startup_loading.refresh_components) {
        $component = [int]$target.component_id
        $entries = @(Get-BG2HDInstalledEntries $log)
        if ($target.only_if_installed -and -not ($entries | Where-Object { [int]$_.Groups[2].Value -eq [int]$target.only_if_installed })) { continue }
        $installed = @($entries | Where-Object { [int]$_.Groups[2].Value -eq $component })
        if ($installed.Count -eq 0 -or (Test-BG2HDAssetHashes $target.files)) { continue }
        Write-GuiProgress 'refresh'
        & $Setup --language $installed[0].Groups[1].Value --skip-at-view --no-exit-pause --noautoupdate --force-install-list $component
        if ($LASTEXITCODE -ne 0 -or -not (Test-BG2HDAssetHashes $target.files)) {
            throw "Actualisation du composant $component echouee."
        }
    }
}

function Update-BG2HDMapOpeningOrder([string]$Setup) {
    $log = Join-Path $game $contract.eeex.detection.weidu_log
    if (-not (Test-Path -LiteralPath $log -PathType Leaf)) { return }
    $entries = Get-Content -LiteralPath $log -Raw -Encoding utf8
    $opening = [regex]::Match($entries, '(?im)^~BG2HD[/\\]BG2HD\.TP2~\s*#(\d+)\s*#6000(?:\s|$)')
    if (-not $opening.Success) { return }
    $later = [regex]::Matches($entries.Substring($opening.Index + $opening.Length),
        '(?im)^~BG2HD[/\\]BG2HD\.TP2~\s*#\d+\s*#(\d+)(?:\s|$)')
    $components = (Read-Json (Join-Path $packageRoot 'manifests/components.json')).components
    $mapIds = @($components | Where-Object { $_.label -match '^map-(?:ar|oh)\d{4}$' } | ForEach-Object { [string]$_.id })
    if (-not ($later | Where-Object { $_.Groups[1].Value -in $mapIds })) { return }

    # WeiDU reinstalls a component at its original position. Remove it first
    # so the new installation sees HD maps added later in the log.
    $language = $opening.Groups[1].Value
    Write-GuiProgress 'refresh'
    Write-Host 'Actualisation de l ouverture rapide de la carte pour la nouvelle selection HD.'
    & $Setup --language $language --skip-at-view --no-exit-pause --force-uninstall-list 6000
    if ($LASTEXITCODE -ne 0) { throw "Retrait du composant carte rapide echoue : $LASTEXITCODE." }
    & $Setup --language $language --skip-at-view --no-exit-pause --force-install-list 6000
    if ($LASTEXITCODE -ne 0) { throw "Reinstallation du composant carte rapide echouee : $LASTEXITCODE." }
}

function Get-BG2HDLauncherStatus() {
    $stateTool = Join-Path $packageRoot 'tools/bg2hd-steam.ps1'
    $status = & powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $stateTool -Action Status -GameRoot $game 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { throw "Controle de l etat BG2 HD Visual Project echoue : $status" }
    return ($status | ConvertFrom-Json)
}

function Invoke-BG2HDUninstall() {
    $before = Get-BG2HDLauncherStatus
    Require ($before.state.game_root -eq $game) 'Etat BG2 HD integre absent ou associe a un autre dossier de jeu.'
    $log = Join-Path $game $contract.eeex.detection.weidu_log
    $ids = @(Get-BG2HDInstalledEntries $log | ForEach-Object { $_.Groups[2].Value })
    if ($before.state.phase -in @('eeex-retained', 'vanilla-removal-incomplete') -and -not $ids.Count) {
        return
    }
    Require ($before.state.phase -in @('installed', 'failed', 'eeex-retained')) 'Etat BG2 HD Visual Project installe absent : rien a retirer avant le choix EEex.'
    if ($ids.Count) {
        $setup = Join-Path $game 'setup-bg2hd.exe'
        Require (Test-Path -LiteralPath $setup -PathType Leaf) 'setup-bg2hd.exe absent de la racine du jeu.'
        Push-Location -LiteralPath $game
        try {
            $language = Read-BG2HDInstallLanguage $log (Join-Path $packageRoot 'manifests') $script:preferredGameLanguage -Automatic
            # Not --uninstall: WeiDU would then damage the dialogues of the mods installed after BG2 HD while putting them back.
            & $setup '--noautoupdate' '--language' $language '--no-exit-pause' '--force-uninstall-list' @ids
            # 3: warnings only, they can come from another mod that WeiDU puts back.
            if ($LASTEXITCODE -notin @(0, 3)) { throw "WeiDU BG2 HD Visual Project termine avec le code $LASTEXITCODE." }
            Require (-not @(Get-BG2HDInstalledEntries $log).Count) 'Des composants BG2 HD sont encore installes.'
        } finally {
            Pop-Location
        }
    }
    $statusObject = Get-BG2HDLauncherStatus
    if ($statusObject.state.phase -in @('installed', 'failed')) {
        # The Core was no longer in WeiDU.log, for example lost while another mod was removed: its own hook did not run.
        & powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $packageRoot 'tools/bg2hd-steam.ps1') -Action Uninstall -GameRoot $game
        if ($LASTEXITCODE -ne 0) { throw "Retrait du lancement BG2 HD echoue : $LASTEXITCODE." }
        $statusObject = Get-BG2HDLauncherStatus
    }
    Require ($statusObject.state.phase -eq 'eeex-retained') 'BG2 HD Visual Project n a pas laisse le shim EEex attendu.'
}

function Invoke-CompleteVanillaRestore() {
    $stateTool = Join-Path $packageRoot 'tools/bg2hd-steam.ps1'
    & powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $stateTool -Action RestoreVanilla -GameRoot $game
    if ($LASTEXITCODE -ne 0) { throw "Retour vanilla complet echoue : $LASTEXITCODE" }
}

function Select-UninstallMode() {
    if ($NonInteractive) { throw 'Le choix du mode de desinstallation exige une confirmation interactive.' }
    do {
        Write-Host ''
        Write-Host (Get-BG2HDText uninstall 'Uninstall BG2 HD')
        Write-Host "  1 - $(Get-BG2HDText keepEeex 'Remove BG2 HD and keep EEex and InfinityLoader.')"
        Write-Host "  2 - $(Get-BG2HDText removeEeex 'Restore the original game and remove EEex.')"
        Write-Host "  L - $(Get-BG2HDText uiLanguage 'Interface language')"
        Write-Host "  A - $(Get-BG2HDText cancel 'Cancel')"
        $choice = (Read-Host (Get-BG2HDText choice 'Your choice')).Trim()
        if ($choice -eq 'L') { Set-BG2HDLanguageInteractively }
    } while ($choice -eq 'L')
    switch -Regex ($choice) {
        '^(1|garder|keep)$' { return 'keep-eeex' }
        '^(2|vanilla|complet)$' {
            if ($script:eeexOrigin -ne 'bg2hd-bootstrap') {
                if (-not (Confirm (Get-BG2HDText eeexOrigin 'EEex may have been installed separately. Continue?'))) { return 'cancel' }
            }
            if (-not (Confirm (Get-BG2HDText confirmRemove 'Confirm removal of BG2 HD and EEex.'))) { return 'cancel' }
            return 'full-vanilla'
        }
        default { return 'cancel' }
    }
}

$packageRoot = if ($GuiPackageRoot) { Resolve-Absolute $GuiPackageRoot } else { Resolve-Absolute (Join-Path $PSScriptRoot '..') }
$contract = Read-Json (Join-Path $packageRoot 'manifests\dependency-bootstrap.json')
$runtime = Read-Json (Join-Path $packageRoot 'manifests\runtime-compatibility.json')
# The first version is the one BG2 HD installs itself.
$script:eeexVersions = @([pscustomobject]@{ version = $contract.eeex.required_version; official_release = $contract.eeex.official_release
    exact_files = $contract.eeex.detection.exact_files }) + @($contract.eeex.also_accepted | Where-Object { $_ })
$script:eeexAccepted = @($script:eeexVersions | ForEach-Object { $_.version }) -join ' / '
if ($Action -in @('Install', 'Inspect')) { Assert-FutureSaveCompatibility $packageRoot }
if ([string]::IsNullOrWhiteSpace($GameRoot)) {
    $GameRoot = Join-Path $PSScriptRoot '..\..'
}
$game = Resolve-Absolute $GameRoot
$profileLanguage = Get-GameProfileLanguage $game
$configuredLanguage = Get-GameLanguage $game
$systemLocale = Get-BG2HDLocale ([Globalization.CultureInfo]::CurrentUICulture.Name)
$script:preferredGameLanguage = @($configuredLanguage, $profileLanguage, $systemLocale, 'en_US') |
    Where-Object { $_ -and (Test-Path -LiteralPath (Join-Path $game "lang/$_/dialog.tlk") -PathType Leaf) } | Select-Object -First 1
if (!$script:preferredGameLanguage) {
    $langRoot = Join-Path $game 'lang'
    if (Test-Path -LiteralPath $langRoot) {
        $script:preferredGameLanguage = Get-ChildItem -LiteralPath $langRoot -Directory | Sort-Object Name |
            Where-Object { $_.Name -match '^[a-z]{2}_[a-z]{2}$' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'dialog.tlk') -PathType Leaf) } |
            Select-Object -First 1 -ExpandProperty Name
    }
}
$gameLocale = Get-BG2HDLocale $(if ($profileLanguage) { $profileLanguage } else { $configuredLanguage })
$script:autoLocale = @($gameLocale, $systemLocale, 'en_US') | Where-Object { $_ } | Select-Object -First 1
if (!$UiLanguage -and (Test-Path -LiteralPath $uiPreferencePath -PathType Leaf)) {
    $UiLanguage = (Get-Content -LiteralPath $uiPreferencePath -Raw -ErrorAction SilentlyContinue) -as [string]
}
$script:uiLocale = Get-BG2HDLocale ([string]$UiLanguage).Trim()
if (!$script:uiLocale) { $script:uiLocale = $script:autoLocale }
Require ([Environment]::Is64BitOperatingSystem) 'Windows x64 requis.'
$gameState = Get-GameState $game
$visualCxxAvailable = Get-VisualCxxState
$eeexState = Get-EEexState $game
$eeexOrigin = Get-EEexOrigin $game
$result = [ordered]@{ game_root = $game; game_state = $gameState; visual_cxx_available = $visualCxxAvailable; eeex_state = $eeexState; action = $Action }
$eeexIssues = if ($eeexState -in @('partial', 'unknown_or_changed')) { Get-EEexIssues $game }
if ($eeexIssues) {
    $result.eeex_missing = $eeexIssues.missing
    $result.eeex_changed = $eeexIssues.changed
    $result.eeex_repairable = $eeexIssues.repairable
    $result.eeex_others_after = $eeexIssues.others_after
    $result.eeex_accepted_versions = $script:eeexAccepted
}
# An unknown EEex is replaced by the default version, whatever it looks like.
$eeexShownVersion = if ($eeexState -eq 'unknown_or_changed') { $script:eeexVersions[0].version } else { $contract.eeex.required_version }

if ($Action -eq 'InspectUninstall') {
    $launcher = Get-BG2HDLauncherStatus
    $result.uninstall_phase = if ($launcher.state.game_root -eq $game) { $launcher.state.phase }
    $result.eeex_origin = $eeexOrigin
    $result.eeex_required_version = $eeexShownVersion
    $result.game_language = $configuredLanguage
    $result.profile_language = $profileLanguage
    $result | ConvertTo-Json
    exit 0
}

if ($Action -eq 'Inspect') {
    if ($GuiPackageRoot) {
        $result.game_language = $configuredLanguage
        $result.profile_language = $profileLanguage
        $result.eeex_required_version = $eeexShownVersion
        $catalog = Read-Json (Join-Path $packageRoot 'manifests/components.json')
        $ids = @($catalog.components | ForEach-Object { [int]$_.id })
        $pending = @(Get-BG2HDPendingComponents (Join-Path $game $contract.eeex.detection.weidu_log) $ids)
        $result.package_components = $ids.Count
        $result.installed_components = $ids.Count - $pending.Count
        $result.installation_complete = $false
        if ($gameState -eq 'bg2hd-steam-shim-installed' -and $eeexState -eq 'compatible' -and
            $ids.Count -gt 0 -and $pending.Count -eq 0) {
            try {
                $installedStatus = Get-BG2HDLauncherStatus
                Require ($installedStatus.state.phase -eq 'installed') 'Etat BG2 HD integre absent.'
                if ($runtime.core_integrity) {
                    Require (Test-BG2HDAssetHashes $runtime.core_integrity.core_files) 'Mise a jour du Core disponible.'
                }
                Assert-FutureSaveCompatibility $game -Installed
                $result.installation_complete = $true
            } catch {
                $result.installation_issue = $_.Exception.Message
            }
        }
    }
    $result | ConvertTo-Json
    exit 0
}

try { Assert-ClosedProcesses $game }
catch {
    Write-Host (Get-BG2HDText closeGame 'Close the game and InfinityLoader, then try again.')
    throw
}
if ($Action -eq 'Uninstall') {
    $mode = if ($NonInteractive -and $GuiPackageRoot -and $GuiUninstallMode) {
        $GuiUninstallMode
    } else {
        Select-UninstallMode
    }
    if ($mode -eq 'cancel') { exit 0 }
    try {
        $unfinished = (Get-BG2HDLauncherStatus).state
        $unfinished = $unfinished.phase -eq 'vanilla-removal-incomplete' -and $unfinished.game_root -eq $game
        # Part of EEex is already gone: only the full removal can be finished.
        if ($unfinished) { $mode = 'full-vanilla' }
        Require ($unfinished -or $eeexState -eq 'compatible') "$(Get-BG2HDText eeexPartial 'Repair EEex, then check again.') ($eeexState) $(if ($eeexIssues) { (@($eeexIssues.missing) + @($eeexIssues.changed)) -join ', ' })"
        if ($NonInteractive -and -not $unfinished -and $mode -eq 'full-vanilla') {
            Require (Test-Path -LiteralPath (Join-Path $game 'setup-EEex.exe') -PathType Leaf) (Get-BG2HDText vanillaSetupMissing 'setup-EEex.exe is missing.')
        }
        Write-GuiProgress 'remove-bg2hd'
        Invoke-BG2HDUninstall
        if ($mode -eq 'full-vanilla') {
            Write-GuiProgress 'restore-vanilla'
            Invoke-CompleteVanillaRestore
        }
        if ($NonInteractive -and $mode -eq 'full-vanilla') {
            Write-Host (Get-BG2HDText vanillaRestored 'Original game restored.')
        } else {
            Write-Host (Get-BG2HDText uninstallDone 'BG2 HD removed.')
        }
    } catch {
        Write-Host (Get-BG2HDText uninstallFailed 'Uninstall interrupted. See the diagnostic output.')
        throw
    }
    exit 0
}
if (-not $visualCxxAvailable) {
    Write-Host (Get-BG2HDText vcRequired 'Microsoft Visual C++ x64 required.')
    if (-not $NonInteractive -and (Confirm "$(Get-BG2HDText download 'Download') Microsoft Visual C++ x64")) { Start-Process $contract.visual_cxx.official_url }
    throw (Get-BG2HDText vcRequired 'Microsoft Visual C++ x64 required.')
}
$selection = $null
if ($GuiRequestPath) {
    Require ((Resolve-Absolute (Join-Path $packageRoot '..')) -eq $game) 'Le paquet doit etre extrait dans le dossier du jeu.'
    Require (Test-Path -LiteralPath (Join-Path $game 'setup-bg2hd.exe') -PathType Leaf) 'setup-bg2hd.exe absent du dossier du jeu.'
    # .NET may put an encoding mark before the JSON object.
    $request = if ($GuiRequestPath -eq 'stdin') { ([Console]::In.ReadToEnd() -replace '^[^{]*') | ConvertFrom-Json } else { Read-Json $GuiRequestPath }
    $gameLanguage = Get-GameLanguage $game
    if (-not $gameLanguage) {
        $gameLanguage = [string]$request.game_language
        Require ($gameLanguage -match '^[a-z]{2}_[a-z]{2}$' -and
            (Test-Path -LiteralPath (Join-Path $game "lang/$gameLanguage/dialog.tlk") -PathType Leaf)) (Get-BG2HDText invalidLanguage 'Specify an installed game language.')
    }
    $selection = Resolve-BG2HDGuiSelection (Join-Path $packageRoot 'manifests') $request
    $selection.game_language = $gameLanguage
    Write-GuiProgress 'prepare'
} elseif (-not $NonInteractive -and -not $WeiDUArguments) {
    $selection = Read-BG2HDInstallSelection (Join-Path $packageRoot 'manifests')
    if ($selection.cancelled) { exit 0 }
}
$eeexNeedsInstall = $false
switch ($eeexState) {
    'compatible' {
        # A first BG2 HD Visual Project installation must remember whether EEex was already
        # present.  Do not guess for installations made by an older package:
        # the full-vanilla path will warn in that deliberately conservative case.
        if ($Action -eq 'Install' -and $eeexOrigin -eq 'unknown') {
            $launcherState = Join-Path $game 'bg2hd\state\steam-launcher.json'
            if (-not (Test-Path -LiteralPath $launcherState -PathType Leaf)) {
                Set-EEexOrigin $game 'pre-existing'
                $eeexOrigin = 'pre-existing'
            }
        }
    }
    'absent' { $eeexNeedsInstall = $true }
    'inactive' { $eeexNeedsInstall = $true }
    'partial' {
        Require $eeexIssues.repairable (Get-EEexProblemText $eeexIssues)
        Write-Host (Get-EEexProblemText $eeexIssues)
        $eeexNeedsInstall = $true
    }
    'unknown_or_changed' { throw (Get-EEexProblemText $eeexIssues) }
    default { throw "Etat EEex inattendu : $eeexState." }
}
if ($eeexNeedsInstall) {
    Write-GuiProgress 'eeex'
    $archive = $null
    try {
        $archive = Get-OfficialEEexArchive
        Install-EEex $archive $(if ($selection.game_language) { $selection.game_language } else { $script:preferredGameLanguage })
        # A repaired EEex was already there: keep the warning before a full removal.
        if ($eeexState -ne 'partial' -or $eeexOrigin -ne 'bg2hd-bootstrap') {
            $eeexOrigin = if ($eeexState -eq 'partial') { 'pre-existing' } else { 'bg2hd-bootstrap' }
            Set-EEexOrigin $game $eeexOrigin
        }
        Write-GuiProgress 'eeex-ready'
    } finally {
        if ($archive -and $archive.temporary -and (Test-Path -LiteralPath $archive.directory)) { Remove-Item -LiteralPath $archive.directory -Recurse -Force }
    }
}
Start-BG2HDWeiDU $selection
Write-GuiProgress 'verify'
$installedStatus = Get-BG2HDLauncherStatus
Require ($installedStatus.state.phase -eq 'installed') 'BG2 HD Visual Project n a pas atteint l etat integre attendu.'
if ($runtime.core_integrity) {
    Require (Test-BG2HDAssetHashes $runtime.core_integrity.core_files) 'Fichiers du Core incomplets.'
}
Assert-FutureSaveCompatibility $game -Installed
if ($null -ne $selection.sprite_interpolation) {
    $owner = 'sprites-approved-creatures-x2'
    $choice = $selection.sprite_interpolation.ToString().ToLowerInvariant()
    & (Join-Path $packageRoot 'tools/bg2hd-config.ps1') -Action Apply -GameRoot $game -Owner $owner `
        -StatePath (Join-Path $game "bg2hd/state/renderer-config-$owner.json") -CreatureInterpolation $choice
    Require ($LASTEXITCODE -eq 0) 'Impossible d appliquer le choix 30 i/s.'
}
Initialize-BG2HDWindowProfile (Get-BG2HDGameProfilePath $game)
Write-Host (Get-BG2HDText modInstalled 'BG2 HD installed')
