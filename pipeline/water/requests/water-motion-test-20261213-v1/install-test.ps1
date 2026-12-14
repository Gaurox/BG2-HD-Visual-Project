$game = "G:\SteamLibrary\steamapps\common\Baldur's Gate II Enhanced Edition"
if (Get-Process -Name Baldur,BaldurReal,InfinityLoader -ErrorAction SilentlyContinue) { throw "Fermer le jeu d'abord" }
Copy-Item -LiteralPath "$PSScriptRoot\fpSEAM.test.glsl" -Destination "$game\override\fpSEAM.glsl" -Force
Copy-Item -LiteralPath "$PSScriptRoot\fpTone.test.glsl" -Destination "$game\override\fpTone.glsl" -Force
Copy-Item -LiteralPath "$PSScriptRoot\InfinityEngine-Enhancer.dll.test" -Destination "$game\InfinityEngine-Enhancer.dll" -Force
Get-FileHash -LiteralPath "$game\override\fpSEAM.glsl", "$game\override\fpTone.glsl", "$game\InfinityEngine-Enhancer.dll" | Select-Object Hash, Path
