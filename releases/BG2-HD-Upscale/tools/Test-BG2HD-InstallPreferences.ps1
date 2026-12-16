[CmdletBinding()]
param([string]$ReleaseRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path)

$ErrorActionPreference = 'Stop'
$packageTools = Join-Path $ReleaseRoot 'bg2hd/tools'
. (Join-Path $packageTools 'bg2hd-install-selection.ps1')
function Read-Json([string]$Path) { Get-Content -LiteralPath $Path -Raw -Encoding utf8 | ConvertFrom-Json }
function Require([bool]$Condition, [string]$Message) { if (-not $Condition) { throw $Message } }
function Get-BG2HDText([string]$Key, [string]$Fallback) { $Fallback }
function Read-Host([string]$Prompt) { $script:answers.Dequeue() }

$tokens = $errors = $null
$installer = [Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $packageTools 'Install-BG2HD.ps1'), [ref]$tokens, [ref]$errors)
Require ($errors.Count -eq 0) 'Install-BG2HD.ps1 does not parse.'
$initProfile = $installer.Find({
    param($node)
    $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Initialize-BG2HDWindowProfile'
}, $false)
. ([scriptblock]::Create($initProfile.Extent.Text))

$workspace = (Resolve-Path -LiteralPath (Join-Path $ReleaseRoot '../..')).Path
$fixture = Join-Path $workspace ('.tmp/install-preferences-' + [Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($fixture)
$manifest = Join-Path $fixture 'runtime.json'
$ini = Join-Path $fixture 'InfinityEngine-Enhancer.ini'
$owner = 'sprites-approved-creatures-x2'
$state = Join-Path $fixture "$owner.json"
function Run-Config([string]$Action, [string]$Choice) {
    $options = if ($Choice) { @('-CreatureInterpolation', $Choice) }
    & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File (Join-Path $packageTools 'bg2hd-config.ps1') `
        -Action $Action -GameRoot $fixture -CompatibilityManifestPath $manifest -StatePath $state -Owner $owner @options
    Require ($LASTEXITCODE -eq 0) "Sprite config $Action failed."
}

try {
    $manifests = Join-Path $ReleaseRoot 'manifests'
    $none = Resolve-BG2HDGuiSelection $manifests @{mode='custom'; components=@(); sprite_interpolation=$false}
    $onlyHd = Resolve-BG2HDGuiSelection $manifests @{mode='custom'; components=@(4200); sprite_interpolation=$false}
    $both = Resolve-BG2HDGuiSelection $manifests @{mode='custom'; components=@(4200); sprite_interpolation=$true}
    $complete = Resolve-BG2HDGuiSelection $manifests @{mode='complete'; sprite_interpolation=$false}
    $legacy = Resolve-BG2HDGuiSelection $manifests @{mode='custom'; components=@(4200)}
    Require (($none.ids -join ',') -eq '0' -and $null -eq $none.sprite_interpolation) 'No sprites must leave the INI alone.'
    Require (($onlyHd.ids -join ',') -eq '0,4200' -and $onlyHd.sprite_interpolation -eq $false) 'HD-only selection was lost.'
    Require (($both.ids -join ',') -eq '0,4200' -and $both.sprite_interpolation) 'Both choices must share the same component.'
    Require ($complete.sprite_interpolation -and $legacy.sprite_interpolation) 'Previous and complete defaults differ.'
    foreach ($invalid in @($true, 'false')) {
        $rejected = $false
        try { Resolve-BG2HDGuiSelection $manifests @{mode='custom'; components=@(); sprite_interpolation=$invalid} | Out-Null }
        catch { $rejected = $true }
        Require $rejected 'An invalid 30 fps request was accepted.'
    }
    foreach ($option in @('0', '1')) {
        $script:answers = [Collections.Generic.Queue[string]]::new([string[]]@('2', '4', $option))
        $console = Read-BG2HDInstallSelection $manifests
        Require (($console.ids -join ',') -eq '0,4200' -and $console.sprite_interpolation -eq ($option -eq '1')) 'Console choices are coupled.'
    }

    $compatibility = Read-Json (Join-Path $manifests 'runtime-compatibility.json')
    $shaders = $compatibility.owned_ini_keys.$owner.Shaders
    $shaders | Add-Member -Force NoteProperty EnableCreatureSpriteInterpolation 'true'
    [IO.File]::WriteAllText($manifest, ($compatibility | ConvertTo-Json -Depth 50))
    $initial = "[Shaders]`r`nEnableCreatureSpriteUpscaleTest = false`r`nEnableCreatureSpriteInterpolation = false ; prior`r`nCustom = keep`r`n"
    $initial += "[ShaderSuite]`r`n[ShaderSuite.CreatureHD]`r`n[ShaderSuite.fpSprite]`r`n[ShaderSuite.fpSELECT]`r`n[Rendering]`r`n"
    [IO.File]::WriteAllText($ini, $initial)
    Run-Config Apply  # Existing r12 combined install or a fresh WeiDU installation.
    Run-Config Apply 'false'
    Require ((Get-Content $ini -Raw) -match 'EnableCreatureSpriteInterpolation = false' -and
        (Get-Content $ini -Raw) -match 'EnableCreatureSpriteUpscaleTest = true') 'HD without interpolation did not stay enabled.'
    Run-Config Apply 'true'
    Require ((Get-Content $ini -Raw) -match 'EnableCreatureSpriteInterpolation = true') 'Re-enabling interpolation failed.'
    Run-Config Apply 'false'
    [IO.File]::WriteAllText($ini, [IO.File]::ReadAllText($ini).Replace('Custom = keep', 'Custom = changed'))
    Run-Config Restore
    Require ([IO.File]::ReadAllText($ini) -ceq $initial.Replace('Custom = keep', 'Custom = changed')) 'Uninstall lost an original key or user edit.'

    $profile = Join-Path $fixture 'new-profile/Baldur.lua'
    Initialize-BG2HDWindowProfile $profile
    Require ((Get-Content -LiteralPath $profile -Raw).Trim() -ceq "SetPrivateProfileString('Window','Full Screen','1')") 'Fresh profile is not fullscreen.'
    foreach ($text in @("SetPrivateProfileString('Window','Full Screen','0')`r`nSetPrivateProfileString('Window','w','800')`r`n",
                        "SetPrivateProfileString('Language','Text','fr_FR')`r`n", '')) {
        [IO.File]::WriteAllText($profile, $text, [Text.UnicodeEncoding]::new($false,$true))
        $before = (Get-FileHash -LiteralPath $profile).Hash
        Initialize-BG2HDWindowProfile $profile
        Require ((Get-FileHash -LiteralPath $profile).Hash -eq $before) 'An existing profile was changed.'
    }
    Write-Output 'INSTALL_PREFERENCES=PASSED'
} finally {
    if (-not ([IO.Path]::GetFullPath($fixture)).StartsWith($workspace + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Fixture outside workspace.'
    }
    Remove-Item -LiteralPath $fixture -Recurse -Force
}
