$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$source = Join-Path $root 'engine/InfinityEngine-Enhancer/source-patchee'
$deps = Join-Path $source 'build-effects-linear-20261122-v1/_deps'
$work = Join-Path $root 'build/beta2-r11'
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = & $vswhere -latest -products '*' -version '[16.0,17.0)' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { throw 'MSVC Visual Studio 2019 x64 introuvable' }
Import-Module (Join-Path $vs 'Common7/Tools/Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64'

$python = & py -3.11 -B -c 'import sys; print(sys.executable)'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$registry = Join-Path $root 'build/beta2-r10/water-registry.json'
& $python -B (Join-Path $PSScriptRoot 'prepare_beta2_r10.py') --registry
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$options = @(
    '-DIEE_BUILD_WINDOWS_DLL=ON'
    '-DIEE_ENABLE_PVR_LIBDEFLATE=ON'
    '-DBUILD_TESTING=ON'
    '-DCMAKE_BUILD_TYPE=Release'
    '-DCMAKE_TRY_COMPILE_CONFIGURATION=Release'
    "-DPython3_EXECUTABLE=$python"
    "-DIEE_WATER_ROUTE2_REGISTRY=$registry"
    '-DIEE_WATER_ROUTE2_ALLOW_REGISTRY_CHANGE=ON'
    "-DFETCHCONTENT_SOURCE_DIR_LIBDEFLATE=$root/.tmp/spellstrike-flight/libdeflate"
    "-DFETCHCONTENT_SOURCE_DIR_MINHOOK=$deps/minhook-src"
    "-DFETCHCONTENT_SOURCE_DIR_SPDLOG=$deps/spdlog-src"
    "-DFETCHCONTENT_SOURCE_DIR_ZLIB=$deps/zlib-src"
)
& cmake -S $source -B "$work/renderer-ninja" -G Ninja @options
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& cmake --build "$work/renderer-ninja" --parallel 8 --target InfinityEngine-Enhancer
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& cmake --build "$work/renderer-ninja" --parallel 8
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& ctest --test-dir "$work/renderer-ninja" --output-on-failure
exit $LASTEXITCODE
