function Read-BG2HDOptionList([string]$Prompt, [string[]]$Allowed, [switch]$AllowAll) {
    while ($true) {
        $reply = (Read-Host $Prompt).Trim()
        if ($AllowAll -and ($reply -eq '' -or $reply -eq '*')) { return $Allowed }
        if (-not $reply) { return }
        $choices = @($reply -split '[,;\s]+' | Select-Object -Unique)
        if (-not ($choices | Where-Object { $_ -notin $Allowed })) { return $choices }
        Write-Host 'Choix inconnu. Verifiez la saisie.'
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

function Resolve-BG2HDGuiSelection([string]$Manifests, [object]$Request) {
    $all = (Read-Json (Join-Path $Manifests 'components.json')).components
    if ($Request.mode -eq 'complete') { return @{ ids = @($all | ForEach-Object { [int]$_.id }) } }
    if ($Request.mode -ne 'custom') { throw 'Mode d installation inconnu.' }

    $byId = @{}
    foreach ($component in $all) { $byId[[int]$component.id] = $component }
    $selected = [System.Collections.Generic.HashSet[int]]::new()
    Add-BG2HDComponent 0 $byId $selected
    foreach ($id in $Request.components) { Add-BG2HDComponent $id $byId $selected }
    if ($selected | Where-Object { $byId[$_].label -match '^map-(?:ar|oh)[0-9]{4}$' }) {
        Add-BG2HDMapOverlays $all $byId $selected
    }
    return @{ ids = @($selected | Sort-Object) }
}

function Read-BG2HDInstallSelection([string]$Manifests) {
    $menu = Read-Json (Join-Path $Manifests 'install-options.json')
    $all = (Read-Json (Join-Path $Manifests 'components.json')).components
    do {
        Write-Host ''
        Write-Host '1. Installation complete'
        Write-Host '2. Installation personnalisee'
        Write-Host '3. Menu WeiDU detaille (installer, reinstaller ou retirer des composants)'
        Write-Host 'Q. Quitter'
        $mode = (Read-Host 'Choix').Trim()
    } until ($mode -in @('1', '2', '3', 'Q'))
    if ($mode -eq 'Q') { return @{ cancelled = $true } }
    if ($mode -eq '3') { return @{ advanced = $true } }
    if ($mode -eq '1') { return @{ ids = @($all | ForEach-Object { [int]$_.id }) } }

    $byId = @{}
    foreach ($component in $all) { $byId[[int]$component.id] = $component }
    $selected = [System.Collections.Generic.HashSet[int]]::new()
    Add-BG2HDComponent $menu.core $byId $selected
    Write-Host 'Le Core et le demarrage optimise sont inclus.'
    $options = @($menu.options | Sort-Object id)
    foreach ($option in $options) { Write-Host "$($option.id). $($option.name)" }
    $numbers = @(Read-BG2HDOptionList 'Numeros separes par des espaces (Entree pour le Core seul)' $options.id)
    foreach ($option in $options | Where-Object { $_.id -in $numbers }) {
        if ($option.match) {
            $family = @($all | Where-Object { $_.label -match $option.match })
            $zones = @($family | ForEach-Object { ($_.label -split '-')[-1].ToUpperInvariant() })
            $chosen = @(Read-BG2HDOptionList "$($option.name) - codes AR/OH (Entree = toutes les zones)" $zones -AllowAll)
            foreach ($component in $family | Where-Object { ($_.label -split '-')[-1] -in $chosen }) {
                Add-BG2HDComponent $component.id $byId $selected
            }
        } elseif ($option.key -eq 'ui') {
            foreach ($item in $menu.interface_options) { Write-Host "$($item.id). $($item.name)" }
            $chosen = @(Read-BG2HDOptionList 'Interface HD - numeros (Entree = toute l interface)' $menu.interface_options.id -AllowAll)
            foreach ($item in $menu.interface_options | Where-Object { $_.id -in $chosen }) {
                Add-BG2HDComponent $item.component $byId $selected
            }
        } else {
            foreach ($id in $option.components) { Add-BG2HDComponent $id $byId $selected }
        }
    }
    $maps = @($selected | Where-Object { $byId[$_].label -match '^map-(?:ar|oh)[0-9]{4}$' })
    if ($maps.Count -gt 0) {
        Add-BG2HDMapOverlays $all $byId $selected
        if (-not $selected.Contains([int]$menu.map_opening)) {
            $answer = @(Read-BG2HDOptionList 'Ouverture rapide de la carte [O/n]' @('O', 'N'))
            if ('N' -notin $answer) { Add-BG2HDComponent $menu.map_opening $byId $selected }
        }
    }
    return @{ ids = @($selected | Sort-Object) }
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

function Read-BG2HDInstallLanguage([string]$Log, [string]$Manifests) {
    $existing = @(Get-BG2HDInstalledEntries $Log)
    if ($existing.Count -gt 0) { return [int]$existing[0].Groups[1].Value }

    $catalog = Read-Json (Join-Path $Manifests 'languages.json')
    $languages = $catalog.supported_game_languages
    $ids = 0..($languages.Count - 1)
    foreach ($id in $ids) { Write-Host "$id. $($languages[$id].steam_language)" }
    $default = [array]::IndexOf(@($languages.directory), $catalog.weidu_default_language)
    do {
        $reply = (Read-Host "Langue de WeiDU (Entree = $($languages[$default].steam_language))").Trim()
        if ($reply -eq '') { return $default }
    } until ($reply -in $ids)
    return [int]$reply
}
