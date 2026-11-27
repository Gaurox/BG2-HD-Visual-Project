# Correctifs de démarrage EEex 1.2.0

- Amont `Bubb13/InfinityLoader`, révision `39051c4a1a670dd4d0ec5fe9ad413b86f9f61383`.
- `0001` modifie `LuaBindingsCore.dll`. `0002` modifie `InfinityLoaderDLL.dll`.
- SHA-256 des DLL officielles et du build d’essai dans le [manifeste](../../releases/BG2-HD-Upscale/manifests/startup-release-candidate.json).
- Développement sur BG2EE Steam 2.7.3.0 x64. Le paquet BG2HD utilise EEex 1.2.0 officiel comme dépendance externe.

## Compilation locale

Dans un prompt développeur VS x64 avec MSVC v145, préparer `$repo` (ce dépôt), `$upstream` (checkout de la révision ci-dessus), `$eeex` (copie d’EEex 1.2.0 officiel) et `$out` (répertoire de compilation hors jeu).

```powershell
git -C $upstream apply "$repo/engine/InfinityLoader/patches/0001-skip-noop-class-table-finalizers.patch"
git -C $upstream apply "$repo/engine/InfinityLoader/patches/0002-cache-simple-pattern-ini-sections.patch"
python -B "$repo/engine/InfinityLoader/make_import_defs.py" $eeex "$out/defs"
$libs = "$upstream/x64/Release"
New-Item -ItemType Directory -Force "$libs/LuaProvider52" | Out-Null
lib.exe /NOLOGO /MACHINE:X64 "/DEF:$out/defs/InfinityLoaderCommon.def" "/OUT:$libs/InfinityLoaderCommon.lib"
lib.exe /NOLOGO /MACHINE:X64 "/DEF:$out/defs/InfinityLoaderUtil.def" "/OUT:$libs/InfinityLoaderUtil.lib"
lib.exe /NOLOGO /MACHINE:X64 "/DEF:$out/defs/LuaProvider.def" "/OUT:$libs/LuaProvider52/LuaProvider.lib"
foreach ($project in 'InfinityLoaderDLL', 'LuaBindingsCore') {
    msbuild.exe "$upstream/$project/$project.vcxproj" "/p:SolutionDir=$upstream\" "/p:OutDir=$out\" `
        /p:Configuration=Release /p:Platform=x64 /p:PostBuildEventUseInBuild=false /nodeReuse:false
    if ($LASTEXITCODE -ne 0) { throw "Échec de compilation $project" }
}
```

Les binaires du manifeste proviennent de MSVC 14.51.36231. Comparer les exports, un démarrage jusqu’au menu et la reconstruction du cache `InfinityLoader.db` si le toolset diffère.
