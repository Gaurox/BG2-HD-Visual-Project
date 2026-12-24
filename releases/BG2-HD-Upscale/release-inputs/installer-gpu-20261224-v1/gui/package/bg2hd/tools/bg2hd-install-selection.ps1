function Read-BG2HDOptionList([string]$Prompt, [string[]]$Allowed, [switch]$AllowAll) {
    while ($true) {
        $reply = (Read-Host $Prompt).Trim()
        if ($AllowAll -and ($reply -eq '' -or $reply -eq '*')) { return $Allowed }
        if (-not $reply) { return }
        $choices = @($reply -split '[,;\s]+' | Select-Object -Unique)
        if (-not ($choices | Where-Object { $_ -notin $Allowed })) { return $choices }
        Write-Host (Get-BG2HDText choice 'Your choice')
    }
}

function Add-BG2HDComponent([int]$Id, [hashtable]$ById, [System.Collections.Generic.HashSet[int]]$Selected) {
    if (-not $ById.ContainsKey($Id)) { throw "Composant BG2HD introuvable ($Id)." }
    if ($Selected.Add($Id)) {
        foreach ($dependency in $ById[$Id].depends_on) {
            Add-BG2HDComponent $dependency $ById $Selected
        }
    }
}

function Add-BG2HDMapOverlays([object[]]$All, [hashtable]$ById, [System.Collections.Generic.HashSet[int]]$Selected) {
    foreach ($overlay in $All | Where-Object { $_.label -like 'overlay-*' }) {
        Add-BG2HDComponent $overlay.id $ById $Selected
    }
}

function Get-BG2HDSpriteInterpolationSelection([int[]]$Ids, [object]$Choice) {
    if ($null -ne $Choice -and $Choice -isnot [bool]) { throw 'Choix 30 i/s invalide.' }
    if (4200 -notin $Ids) {
        if ($Choice -eq $true) { throw 'Les sprites HD sont requis pour le 30 i/s.' }
        return
    }
    # Older request files and the complete installation keep the combined default.
    if ($null -eq $Choice) { return $true }
    return $Choice
}

function Resolve-BG2HDGuiSelection([string]$Manifests, [object]$Request) {
    $all = (Read-Json (Join-Path $Manifests 'components.json')).components
    if ($Request.mode -eq 'complete') {
        $ids = @($all | ForEach-Object { [int]$_.id })
        return @{ ids = $ids; sprite_interpolation = Get-BG2HDSpriteInterpolationSelection $ids $null }
    }
    if ($Request.mode -ne 'custom') { throw 'Mode d installation inconnu.' }

    $byId = @{}
    foreach ($component in $all) { $byId[[int]$component.id] = $component }
    $selected = [System.Collections.Generic.HashSet[int]]::new()
    Add-BG2HDComponent 0 $byId $selected
    foreach ($id in $Request.components) { Add-BG2HDComponent $id $byId $selected }
    if ($selected | Where-Object { $byId[$_].label -match '^map-(?:ar|oh)[0-9]{4}$' }) {
        Add-BG2HDMapOverlays $all $byId $selected
    }
    $ids = @($selected | Sort-Object)
    return @{ ids = $ids; sprite_interpolation = Get-BG2HDSpriteInterpolationSelection $ids $Request.sprite_interpolation }
}

function Read-BG2HDInstallSelection([string]$Manifests) {
    $menu = Read-Json (Join-Path $Manifests 'install-options.json')
    $all = (Read-Json (Join-Path $Manifests 'components.json')).components
    do {
        Write-Host ''
        Write-Host "1. $(Get-BG2HDText complete 'Complete')"
        Write-Host "2. $(Get-BG2HDText custom 'Custom')"
        Write-Host '3. WeiDU'
        Write-Host "L. $(Get-BG2HDText uiLanguage 'Interface language')"
        Write-Host "Q. $(Get-BG2HDText cancel 'Cancel')"
        $mode = (Read-Host (Get-BG2HDText choice 'Your choice')).Trim()
        if ($mode -eq 'L') { Set-BG2HDLanguageInteractively }
    } until ($mode -in @('1', '2', '3', 'Q'))
    if ($mode -eq 'Q') { return @{ cancelled = $true } }
    if ($mode -eq '3') { return @{ advanced = $true } }
    if ($mode -eq '1') {
        $ids = @($all | ForEach-Object { [int]$_.id })
        return @{ ids = $ids; sprite_interpolation = Get-BG2HDSpriteInterpolationSelection $ids $null }
    }

    $byId = @{}
    foreach ($component in $all) { $byId[[int]$component.id] = $component }
    $selected = [System.Collections.Generic.HashSet[int]]::new()
    Add-BG2HDComponent $menu.core $byId $selected
    Write-Host (Get-BG2HDText coreHint 'Core included.')
    $options = @($menu.options | Sort-Object id)
    $keys = @{ 'custom-animations' = 'animations'; ui = 'interface'; descriptions = 'itemDescriptions'; 'map-opening' = 'mapOpening' }
    foreach ($option in $options) {
        $key = if ($keys.ContainsKey($option.key)) { $keys[$option.key] } else { $option.key }
        Write-Host "$($option.id). $(Get-BG2HDText $key $option.name)"
    }
    $numbers = @(Read-BG2HDOptionList "$(Get-BG2HDText choice 'Your choice') (1 2 ...)" $options.id)
    $interpolation = $null
    foreach ($option in $options | Where-Object { $_.id -in $numbers }) {
        if ($option.choices) {
            $family = @($option.choices | Where-Object { $byId.ContainsKey([int]$_.component) })
            if ($family.Count -eq 0) { continue }
            foreach ($item in $family) { Write-Host "$($item.area) - $(Get-BG2HDText $item.area $item.name)" }
            $chosen = @(Read-BG2HDOptionList "$(Get-BG2HDText animations 'Custom Animations') (AR..., *)" $family.area -AllowAll)
            foreach ($item in $family | Where-Object { $_.area -in $chosen }) {
                Add-BG2HDComponent $item.component $byId $selected
            }
        } elseif ($option.match) {
            $family = @($all | Where-Object { $_.label -match $option.match })
            $zones = @($family | ForEach-Object { ($_.label -split '-')[-1].ToUpperInvariant() })
            $zones -join ' ' | Write-Host
            $chosen = @(Read-BG2HDOptionList "$(Get-BG2HDText $option.key $option.name) (AR..., OH..., *)" $zones -AllowAll)
            foreach ($component in $family | Where-Object { ($_.label -split '-')[-1] -in $chosen }) {
                Add-BG2HDComponent $component.id $byId $selected
            }
        } elseif ($option.key -eq 'ui') {
            $interfaceKeys = @{ 100 = 'mainMenu'; 110 = 'selector'; 120 = 'hud'; 125 = 'atlases' }
            foreach ($item in $menu.interface_options) { Write-Host "$($item.id). $(Get-BG2HDText $interfaceKeys[[int]$item.component] $item.name)" }
            $chosen = @(Read-BG2HDOptionList "$(Get-BG2HDText interface 'Interface') (1 2 ..., *)" $menu.interface_options.id -AllowAll)
            foreach ($item in $menu.interface_options | Where-Object { $_.id -in $chosen }) {
                Add-BG2HDComponent $item.component $byId $selected
            }
        } else {
            foreach ($id in $option.components) { Add-BG2HDComponent $id $byId $selected }
            if ($option.interpolation) {
                $answer = @(Read-BG2HDOptionList "$(Get-BG2HDText spriteInterpolation '30 fps Creature Animation') [$(Get-BG2HDText yesNo '1 = Yes, 0 = No')]" @('0', '1'))
                $interpolation = '1' -in $answer
            }
        }
    }
    $maps = @($selected | Where-Object { $byId[$_].label -match '^map-(?:ar|oh)[0-9]{4}$' })
    if ($maps.Count -gt 0) {
        Add-BG2HDMapOverlays $all $byId $selected
        if (-not $selected.Contains([int]$menu.map_opening)) {
            $answer = @(Read-BG2HDOptionList "$(Get-BG2HDText mapOpening 'Fast Local Map Opening') [$(Get-BG2HDText yesNo '1 = Yes, 0 = No')]" @('0', '1', 'O', 'N'))
            if ('N' -notin $answer -and '0' -notin $answer) { Add-BG2HDComponent $menu.map_opening $byId $selected }
        }
    }
    $ids = @($selected | Sort-Object)
    return @{ ids = $ids; sprite_interpolation = Get-BG2HDSpriteInterpolationSelection $ids $interpolation }
}

function Get-BG2HDInstalledEntries([string]$Log) {
    if (-not (Test-Path -LiteralPath $Log -PathType Leaf)) { return }
    $text = Get-Content -LiteralPath $Log -Raw -Encoding utf8
    [regex]::Matches($text, '(?im)^~BG2HD[/\\]BG2HD\.TP2~\s*#(\d+)\s*#(\d+)(?:\s|$)')
}

function Get-BG2HDPendingComponents([string]$Log, [int[]]$Selected) {
    $installed = [System.Collections.Generic.HashSet[int]]::new()
    foreach ($entry in Get-BG2HDInstalledEntries $Log) {
        [void]$installed.Add([int]$entry.Groups[2].Value)
    }
    $Selected | Where-Object { -not $installed.Contains($_) }
}

function Read-BG2HDInstallLanguage([string]$Log, [string]$Manifests, [string]$GameLanguage, [switch]$Automatic) {
    $existing = @(Get-BG2HDInstalledEntries $Log)
    if ($existing.Count -gt 0) { return [int]$existing[0].Groups[1].Value }

    $catalog = Read-Json (Join-Path $Manifests 'languages.json')
    $languages = $catalog.supported_game_languages
    $ids = 0..($languages.Count - 1)
    # WeiDU writes lang_dir in lower case.
    $default = [array]::IndexOf(@($languages.locale | ForEach-Object { $_.ToLowerInvariant() }), $GameLanguage.ToLowerInvariant())
    if ($default -lt 0) { $default = [array]::IndexOf(@($languages.directory), $catalog.weidu_default_language) }
    if ($Automatic) { return $default }
    foreach ($id in $ids) {
        $code = $languages[$id].locale
        $index = [array]::IndexOf($script:availableLocales, $code)
        $name = if ($index -ge 0 -and $script:messages['native']) { $script:messages['native'][$index] } else { $languages[$id].steam_language }
        Write-Host "$id. $name"
    }
    do {
        $reply = (Read-Host "$(Get-BG2HDText choice 'Your choice') WeiDU [$default]").Trim()
        if ($reply -eq '') { return $default }
    } until ($reply -in $ids)
    return [int]$reply
}
