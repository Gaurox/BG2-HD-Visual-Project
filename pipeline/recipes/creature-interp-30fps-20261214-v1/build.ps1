$ErrorActionPreference='Stop'
$root=(Get-Location).Path
$work=$(if($args[0]){$args[0]}else{Join-Path $root ".work/creature-interp-30fps-tracked-20261214-v1"}); New-Item -ItemType Directory -Force $work | Out-Null
$deps=Join-Path $root 'engine/InfinityEngine-Enhancer/source-patchee/build-effects-linear-20261122-v1/_deps'
$vswhere=Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs=& $vswhere -latest -products '*' -version '[16.0,17.0)' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if(-not $vs){throw 'VS 2019 introuvable'}
Import-Module (Join-Path $vs 'Common7/Tools/Microsoft.VisualStudio.DevShell.dll')
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64'
$python='C:/Users/Adrien/AppData/Local/Programs/Python/Python311/python.exe'
$options=@('-DIEE_BUILD_WINDOWS_DLL=ON','-DIEE_ENABLE_PVR_LIBDEFLATE=ON','-DBUILD_TESTING=ON',
    '-DCMAKE_BUILD_TYPE=Release','-DCMAKE_TRY_COMPILE_CONFIGURATION=Release',
    "-DPython3_EXECUTABLE=$python",
    "-DIEE_WATER_ROUTE2_REGISTRY=$root/build/beta2-r10/water-registry.json",
    '-DIEE_WATER_ROUTE2_ALLOW_REGISTRY_CHANGE=ON',
    "-DFETCHCONTENT_SOURCE_DIR_LIBDEFLATE=$root/.tmp/spellstrike-flight/libdeflate",
    "-DFETCHCONTENT_SOURCE_DIR_MINHOOK=$deps/minhook-src",
    "-DFETCHCONTENT_SOURCE_DIR_SPDLOG=$deps/spdlog-src",
    "-DFETCHCONTENT_SOURCE_DIR_ZLIB=$deps/zlib-src")
& cmake -S "$root/engine/InfinityEngine-Enhancer/source-patchee" -B "$work/runtime-build" -G Ninja @options *> "$work/configure.log"
if($LASTEXITCODE -ne 0){ Get-Content "$work/configure.log" -Tail 25; exit $LASTEXITCODE }
& cmake --build "$work/runtime-build" --parallel 10 --target InfinityEngine-Enhancer iee_tests iee_creature_interpolation_probe *> "$work/build.log"
if($LASTEXITCODE -ne 0){
  Select-String -Path "$work/build.log" -Pattern 'error |fatal |FAILED:' | Select-Object -Last 14
  exit $LASTEXITCODE
}
Get-FileHash -LiteralPath "$work/runtime-build/InfinityEngine-Enhancer.dll"
