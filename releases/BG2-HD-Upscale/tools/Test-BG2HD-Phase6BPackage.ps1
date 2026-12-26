[CmdletBinding()]
param([Parameter(Mandatory)] [string]$ArchivePath)

$ErrorActionPreference = 'Stop'
function Require([bool]$Condition, [string]$Message) { if (-not $Condition) { throw $Message } }
function Hash-Stream([IO.Stream]$Stream) {
    $sha = [Security.Cryptography.SHA256]::Create()
    try { ([BitConverter]::ToString($sha.ComputeHash($Stream))).Replace('-', '') }
    finally { $sha.Dispose() }
}
function Read-ZipJson($Zip, [string]$Path) {
    $entry = $Zip.GetEntry($Path)
    Require ($null -ne $entry) "Manifeste absent : $Path"
    $reader = [IO.StreamReader]::new($entry.Open())
    try { $reader.ReadToEnd() | ConvertFrom-Json }
    finally { $reader.Dispose() }
}

$archive = (Resolve-Path -LiteralPath $ArchivePath).Path
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($archive)
try {
    $entries = @($zip.Entries | Where-Object { -not $_.FullName.EndsWith('/') })
    $names = @($entries.FullName)
    # 1.0.0 r2+: readable .cmd console launchers and the locally rebuilt WeiDU 251 engine.
    $head = Read-ZipJson $zip 'BUILD-MANIFEST.json'
    $antivirusClean = $null -ne $head.weidu_engine
    $launchers = if ($antivirusClean) { @('Install-BG2HD.cmd', 'Uninstall-BG2HD.cmd') } else { @('Install-BG2HD.exe', 'Uninstall-BG2HD.exe') }
    $weiduHash = if ($antivirusClean) { '204EA856CE4C830D0C67988F9EBAAC1C5171C8C8C2715E999E05D638B326BE3F' } else { 'AD70F5897A6D0BA4B0D226F845A9B14CF345F56CC9697CA8D05CAC9FE4932C1A' }
    $required = $launchers + @('setup-bg2hd.exe', 'BUILD-STATUS.txt', 'BUILD-MANIFEST.json', 'checksums.sha256', 'README.md', 'README_FR.md', 'README_EN.md', 'CHANGELOG.md', 'KNOWN_ISSUES.md', 'tools/Test-BG2HD-FutureSaveCompatibility.ps1', 'tools/Test-BG2HD-AR0413Contract.ps1', 'docs/RECOVERY.md', 'docs/COMPATIBILITY.md', 'docs/LICENCES.md', 'docs/DISTRIBUTION_POLICY.md', 'bg2hd/bg2hd.tp2', 'bg2hd/tools/Install-BG2HD.ps1', 'bg2hd/manifests/dependency-bootstrap.json', 'bg2hd/manifests/runtime-compatibility.json')
    $required += @(
        'bg2hd/manifests/map-release-assemblies.json', 'bg2hd/manifests/map-release-candidates.csv',
        'LICENSE', 'THIRD_PARTY_NOTICES.md', 'licenses/README.md',
        'licenses/INFINITYENGINE-ENHANCER-MIT.txt', 'licenses/DSHADERS-MIT.txt',
        'licenses/SPDLOG-MIT.txt', 'licenses/FMT-MIT.txt', 'licenses/MINHOOK-BSD.txt',
        'licenses/ZLIB.txt', 'licenses/GPL-2.0.txt', 'licenses/NEARINFINITY-LICENSE.txt', 'licenses/WEIDU-SOURCE.md'
    )
    # 1.0.0 r10+: public notices, working documents stay in the repository.
    $workingDocuments = @('ARCHITECTURE', 'DEPENDENCY_BOOTSTRAP', 'MANIFESTS', 'INSTALLER_AND_UPSCALE_WORKFLOW', 'LOCALIZATION', 'STEAM_INTEGRATION', 'TESTING') | ForEach-Object { "docs/$_.md" }
    if ($head.public_notices) {
        foreach ($path in @($head.public_notices.removed_documents) + $workingDocuments) { Require ($names -notcontains $path) "Document de travail present : $path" }
    } else { $required += $workingDocuments }
    foreach ($path in $required) { Require ($names -contains $path) "Archive incomplet : $path" }
    $weiduStream = $zip.GetEntry('setup-bg2hd.exe').Open()
    try { Require ((Hash-Stream $weiduStream) -eq $weiduHash) 'Binaire WeiDU hors contrat GPL.' } finally { $weiduStream.Dispose() }
    $sourceEntry = $zip.GetEntry('sources/weidu-v249.00.tar.gz')
    if ($sourceEntry) {
        $sourceStream = $sourceEntry.Open()
        try { Require ((Hash-Stream $sourceStream) -eq 'C32725CE34D5B3F9D23094DB79A5EEDE079EAF9E69622306F51B8CD5373B8595') 'Source correspondante WeiDU incorrecte.' } finally { $sourceStream.Dispose() }
    }
    Require (($names | Where-Object { $_ -match '(^|/)(Baldur(?:Real)?\.exe|EEex\.dll|InfinityLoader\.exe|.*\.log|.*\.sav)$' }).Count -eq 0) 'Archive contient un fichier interdit.'
    Require (($names | Where-Object { $_ -match '(^|/)(PHASE[0-9]|release-inputs|validation|dist-local)/' }).Count -eq 0) 'Archive contient une preuve ou un input interne.'
    $checksums = @{}
    $reader = [IO.StreamReader]::new(($zip.GetEntry('checksums.sha256')).Open())
    try {
        while (-not $reader.EndOfStream) {
            $line = $reader.ReadLine()
            if ($line -match '^([0-9A-F]{64})  (.+)$') { $checksums[$Matches[2]] = $Matches[1] } else { throw "Ligne checksum invalide : $line" }
        }
    } finally { $reader.Dispose() }
    $buildReader = [IO.StreamReader]::new(($zip.GetEntry('BUILD-MANIFEST.json')).Open())
    try { $buildText = $buildReader.ReadToEnd(); $build = $buildText | ConvertFrom-Json } finally { $buildReader.Dispose() }
    if ($build.version -match '^(\d+\.\d+\.\d+)(?:-beta\.(\d+))?$') {
        $coreVersion = [version]$Matches[1]
        $betaNumber = if ($Matches.ContainsKey(2)) { [int]$Matches[2] } else { [int]::MaxValue }
        $successor = $coreVersion -gt [version]'0.1.0' -or
            ($coreVersion -eq [version]'0.1.0' -and ($betaNumber -gt 2 -or
                ($betaNumber -eq 2 -and $build.revision -match '^r(\d+)$' -and [int]$Matches[1] -gt 5)))
        if ($successor) {
            if ($build.area_animation_variant -eq 'x4') {
                $x4Builder = "prepare_beta2_$($build.revision)_area_x4.py"
                Require (Test-Path -LiteralPath (Join-Path $PSScriptRoot $x4Builder)) "Verificateur x4 absent : $x4Builder"
                & python -B (Join-Path $PSScriptRoot $x4Builder) --verify $archive
                Require ($LASTEXITCODE -eq 0) 'Projection x4 des animations de décor invalide.'
            } else {
                & python -B (Join-Path $PSScriptRoot 'project_ar2804_waterfall.py') $archive
                Require ($LASTEXITCODE -eq 0) 'Le raccord de cascade AR2804 validé et son routage WeiDU sont requis.'
                if ($build.area_animation_variant -eq 'x2') {
                    $x2Builder = if ($build.version -eq '1.0.0') {
                        "prepare_final_$($build.revision)_area_x2.py"
                    } else { "prepare_beta2_$($build.revision)_area_x2.py" }
                    Require (Test-Path -LiteralPath (Join-Path $PSScriptRoot $x2Builder)) "Verificateur x2 absent : $x2Builder"
                    & python -B (Join-Path $PSScriptRoot $x2Builder) --verify $archive
                    Require ($LASTEXITCODE -eq 0) 'Derivation x2 invalide.'
                }
            }
        }
    }
    if ($build.map_opening) {
        $planPath = 'bg2hd/manifests/map-opening-install.json'
        $plan = Read-ZipJson $zip $planPath
        $mapOpening = (Read-ZipJson $zip 'bg2hd/manifests/map-opening-release-candidate.json').package
        Require ($plan.rendererHash -ceq $checksums['bg2hd/renderer/InfinityEngine-Enhancer.dll'] -and
            $plan.rendererHash -ceq $build.renderer_dll_sha256) 'Le composant 6000 attend un autre renderer.'
        Require ($plan.version -eq 1 -and $plan.variants.Count -eq $build.map_opening.variants -and
            $mapOpening.component -eq $build.map_opening.component -and
            $mapOpening.renderer_sha256 -ceq $plan.rendererHash -and
            $mapOpening.install_plan_sha256 -ceq $checksums[$planPath]) 'Contrat du composant 6000 incoherent.'
    }
    $hashedEntries = @($entries | Where-Object { $_.FullName -ne 'checksums.sha256' })
    Require ($checksums.Count -eq $hashedEntries.Count) 'Inventaire checksums incomplet.'
    foreach ($entry in $hashedEntries) {
        Require ($checksums.ContainsKey($entry.FullName)) "Checksum absent : $($entry.FullName)"
        $stream = $entry.Open(); try { Require ((Hash-Stream $stream) -eq $checksums[$entry.FullName]) "Checksum incorrect : $($entry.FullName)" } finally { $stream.Dispose() }
        # ZIP timestamps have no timezone.  ZipArchive exposes the same fixed
        # DOS value using the local offset, so compare its calendar value.
        Require ($entry.LastWriteTime.DateTime -eq [DateTime]::new(1980,1,1,0,0,0)) "Timestamp ZIP non deterministe : $($entry.FullName)"
    }
    Require ($build.package_kind -in @('local-alpha-not-public', 'local-beta-not-public', 'local-open-beta', 'local-final-not-public')) 'Statut de package invalide.'
    if ($build.package_kind -in @('local-beta-not-public', 'local-open-beta')) {
        $reporter = 'bg2hd/options/BG2HD-BetaReport.exe'
        $reporterEntry = $zip.GetEntry($reporter)
        Require ($null -ne $reporterEntry -and $reporterEntry.Length -eq $build.beta_reporter.bytes -and
            $checksums[$reporter] -ceq $build.beta_reporter.sha256) 'Contrat du signalement bêta incohérent.'
        $tp2Reader = [IO.StreamReader]::new($zip.GetEntry('bg2hd/bg2hd.tp2').Open())
        try {
            Require ($tp2Reader.ReadToEnd().Contains("COPY ~$reporter~ ~BG2HD-BetaReport.exe~")) 'Signalement absent du Core.'
        } finally { $tp2Reader.Dispose() }
    }
    if ($build.package_kind -eq 'local-final-not-public') {
        Require ($null -eq $build.beta_reporter -and $null -eq $zip.GetEntry('bg2hd/options/BG2HD-BetaReport.exe') -and
            $null -eq $zip.GetEntry('BETA-TEST.txt')) 'Le paquet final contient le rapporteur beta.'
        Require ($null -eq $sourceEntry -and ($names | Where-Object { $_ -match '\.(zip|7z|rar|tar|gz|tgz|bz2|xz|cab|iso)$' }).Count -eq 0) 'Archive imbriquee dans le paquet Nexus.'
        $sourceInventory = Read-ZipJson $zip 'bg2hd/manifests/weidu-source-inventory.json'
        $sourceRoot = if ($antivirusClean) { 'sources/weidu-251.00/' } else { 'sources/weidu-v249.00/' }
        $sourceCount = if ($antivirusClean) { 291 } else { 264 }
        $sourceFiles = @($names | Where-Object { $_.StartsWith('sources/') })
        $sourceOrigin = if ($antivirusClean) { $sourceInventory.engine_sha256 -ceq $weiduHash } else {
            $sourceInventory.upstream_archive_sha256 -ceq 'C32725CE34D5B3F9D23094DB79A5EEDE079EAF9E69622306F51B8CD5373B8595' }
        Require ($sourceOrigin -and $sourceInventory.files.Count -eq $sourceCount -and
            $sourceFiles.Count -eq $sourceCount) 'Inventaire de la source WeiDU extrait incomplet.'
        if ($antivirusClean) {
            Require (-not ($names -contains 'Install-BG2HD.exe') -and -not ($names -contains 'Uninstall-BG2HD.exe')) 'Ancien lanceur texte EXE present.'
            foreach ($path in @('bg2hd/startup/BG2HD.ico', 'bg2hd/startup/BG2HD-Installer.png', 'bg2hd/tools/Invoke-BG2HDGui.ps1')) {
                Require ($names -contains $path) "Ressource de l installateur graphique absente : $path"
            }
        }
        foreach ($file in $sourceInventory.files) {
            $entry = $zip.GetEntry($file.path)
            Require ($file.path.StartsWith($sourceRoot) -and $null -ne $entry -and $entry.Length -eq $file.bytes -and
                $checksums[$file.path] -ceq $file.sha256) "Source WeiDU hors contrat : $($file.path)"
        }
        $finalRuntime = Read-ZipJson $zip 'bg2hd/manifests/runtime-compatibility.json'
        Require ($null -eq $finalRuntime.beta_reporter -and $null -ne $finalRuntime.core_integrity.core_files) 'Contrat Core final absent.'
        $grouped = Read-ZipJson $zip 'bg2hd/manifests/area-animation-grouped-1.0.0-r1.json'
        Require ($grouped.areas.Count -eq 229 -and $grouped.converted_frames -eq 18131 -and
            ($names | Where-Object { $_ -match '\.grouped$' }).Count -eq 233 -and
            $finalRuntime.owned_ini_keys.'core-steam'.Shaders.EnableProgressiveAreaAnimation -eq 'false') 'Contrat des decors groupes incoherent.'
    } else {
        Require ($null -ne $sourceEntry) 'Archive correspondante WeiDU absente.'
    }
    Require ($build.bootstrap_launcher_sha256 -match '^[A-F0-9]{64}$') 'Empreinte bootstrap absente.'
    Require ($build.uninstall_launcher_sha256 -match '^[A-F0-9]{64}$') 'Empreinte lanceur de desinstallation absente.'
    if ($build.visual_installer) {
        $gui = $zip.GetEntry('Install-BG2HD-GUI.exe')
        Require ($null -ne $gui -and $gui.Length -eq $build.visual_installer.bytes -and
            $checksums['Install-BG2HD-GUI.exe'] -eq $build.visual_installer.sha256) 'Installateur graphique absent ou hors contrat.'
        Require ($checksums['bg2hd/manifests/install-options.json'] -eq $build.installer_choices.sha256) 'Catalogue de l installateur graphique incoherent.'
        $optionsPaths = @('bg2hd/options/M_BG2HDO.lua', 'bg2hd/options/BG2HDOPT.menu',
            'bg2hd/options/BG2HDOptions.dll', 'bg2hd/options/BG2HD-ContentWorker.ps1')
        Require (@($build.game_options).Count -eq $optionsPaths.Count) 'Inventaire du menu d options incomplet.'
        foreach ($path in $optionsPaths) {
            $pin = @($build.game_options | Where-Object { $_.path -eq $path })
            $entry = $zip.GetEntry($path)
            Require ($pin.Count -eq 1 -and $null -ne $entry -and $entry.Length -eq $pin[0].bytes -and
                $checksums[$path] -eq $pin[0].sha256) "Fichier du menu d options absent ou hors contrat : $path"
        }
    }
    if ($build.visual_uninstaller) {
        $gui = $zip.GetEntry('Uninstall-BG2HD-GUI.exe')
        Require ($null -ne $gui -and $gui.Length -eq $build.visual_uninstaller.bytes -and
            $checksums['Uninstall-BG2HD-GUI.exe'] -ceq $build.visual_uninstaller.sha256) 'Desinstalleur graphique absent ou hors contrat.'
    }
    $launcherEntry = $zip.GetEntry($launchers[0])
    $launcherStream = $launcherEntry.Open(); try { Require ((Hash-Stream $launcherStream) -eq $build.bootstrap_launcher_sha256) 'Empreinte bootstrap invalide.' } finally { $launcherStream.Dispose() }
    $uninstallEntry = $zip.GetEntry($launchers[1])
    $uninstallStream = $uninstallEntry.Open(); try { Require ((Hash-Stream $uninstallStream) -eq $build.uninstall_launcher_sha256) 'Empreinte lanceur de desinstallation invalide.' } finally { $uninstallStream.Dispose() }
    $renderer = Read-ZipJson $zip 'bg2hd/manifests/renderer-bundle.json'
    Require ($renderer.status -in @('integrated-awaiting-clean-lifecycle-test','integrated-in-place-awaiting-user-lifecycle-test')) 'Statut renderer archive invalide.'
    foreach($file in @($renderer.files)) {
        $entry = $zip.GetEntry(('bg2hd/renderer/' + $file.path))
        Require ($null -ne $entry) "Renderer absent de l archive : $($file.path)"
        Require ($entry.Length -eq [int64]$file.bytes) "Taille renderer archive invalide : $($file.path)"
        $stream = $entry.Open(); try { Require ((Hash-Stream $stream) -eq $file.sha256) "Hash renderer archive invalide : $($file.path)" } finally { $stream.Dispose() }
    }
    $runtime = Read-ZipJson $zip 'bg2hd/manifests/runtime-compatibility.json'
    if ($runtime.startup_splash) {
        foreach ($file in @(@{name='BG2HD-Splash.exe'; pin=$runtime.startup_splash.launcher},
                            @{name='BG2HD-Startup.png'; pin=$runtime.startup_splash.image})) {
            $entry = $zip.GetEntry(('bg2hd/startup/' + $file.name))
            Require ($null -ne $entry -and $entry.Length -eq [int64]$file.pin.bytes) "Fichier de demarrage absent ou de taille incorrecte : $($file.name)"
            $stream = $entry.Open()
            try { Require ((Hash-Stream $stream) -eq $file.pin.sha256) "Hash demarrage invalide : $($file.name)" }
            finally { $stream.Dispose() }
        }
        Require ($build.installed_payload.startup_splash_bytes -eq ($runtime.startup_splash.launcher.bytes + $runtime.startup_splash.image.bytes)) 'Volume de demarrage incoherent.'
    }
    # Every map event called by the TP2 must be accepted by the packaged script (r6 regression).
    $tp2Reader = [IO.StreamReader]::new($zip.GetEntry('bg2hd/bg2hd.tp2').Open())
    try { $tp2Text = $tp2Reader.ReadToEnd() } finally { $tp2Reader.Dispose() }
    $eventEntry = $zip.GetEntry('bg2hd/tools/bg2hd-map-events.ps1')
    Require ($null -ne $eventEntry) 'Script des evenements de carte absent.'
    $eventReader = [IO.StreamReader]::new($eventEntry.Open())
    try { $eventText = $eventReader.ReadToEnd() } finally { $eventReader.Dispose() }
    $accepted = @([regex]::Matches(([regex]::Match($eventText, "ValidateSet\('AR[^)]*\)").Value), 'AR\d{4}') | ForEach-Object Value)
    $called = @([regex]::Matches($tp2Text, 'bg2hd-map-events\.ps1 -Action \w+ -Area (AR\d{4})') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique)
    $missing = @($called | Where-Object { $_ -notin $accepted })
    Require ($missing.Count -eq 0) "Zones appelees par le TP2 mais refusees par bg2hd-map-events.ps1 : $($missing -join ', ')"
    # Upgrade refresh pins must match the shipped payload, or the installer reinstalls in a loop (r6-r8 x4 regression).
    if ($runtime.renderer.startup_loading.refresh_components) {
        $shipped = @{}
        foreach ($row in @((Read-ZipJson $zip 'bg2hd/manifests/content.json').entries)) { $shipped[$row.destination] = ([string]$row.sha256).ToUpperInvariant() }
        $stale = @(foreach ($target in @($runtime.renderer.startup_loading.refresh_components)) {
            foreach ($pin in $target.files.PSObject.Properties) {
                if ($shipped.ContainsKey($pin.Name) -and $shipped[$pin.Name] -ne ([string]$pin.Value).ToUpperInvariant()) { "$($target.component_id):$($pin.Name)" }
            }
        })
        Require ($stale.Count -eq 0) "Empreintes d actualisation differentes du contenu livre : $($stale -join ', ')"
    }
    Require ($buildText -match '"fixed_zip_timestamp_utc"\s*:\s*"1980-01-01T00:00:00Z"') 'Contrat d horodatage invalide.'
    'PHASE6B_PACKAGE=PASSED'
} finally { $zip.Dispose() }
