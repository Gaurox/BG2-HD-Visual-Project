$game = "G:\SteamLibrary\steamapps\common\Baldur's Gate II Enhanced Edition"
if (Get-Process -Name Baldur,BaldurReal,InfinityLoader -ErrorAction SilentlyContinue) { throw "Fermer le jeu d'abord" }
Copy-Item -LiteralPath "$PSScriptRoot\fpSEAM.original.glsl" -Destination "$game\override\fpSEAM.glsl" -Force
Copy-Item -LiteralPath "$PSScriptRoot\fpTone.original.glsl" -Destination "$game\override\fpTone.glsl" -Force
Copy-Item -LiteralPath "$PSScriptRoot\InfinityEngine-Enhancer.dll.original" -Destination "$game\InfinityEngine-Enhancer.dll" -Force
# attendu : fpSEAM 0712D5CF..., fpTone 648099ED..., DLL 0064EB21...
Get-FileHash -LiteralPath "$game\override\fpSEAM.glsl", "$game\override\fpTone.glsl", "$game\InfinityEngine-Enhancer.dll" | Select-Object Hash, Path
