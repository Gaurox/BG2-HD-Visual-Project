$ErrorActionPreference='Stop'; Set-Location $PSScriptRoot
$rel='G:/AI/BG2_Upscale/releases/BG2-HD-Upscale'
$csc="${env:ProgramFiles(x86)}/Microsoft Visual Studio/2019/BuildTools/MSBuild/Current/Bin/Roslyn/csc.exe"
$lines=Get-ChildItem package/bg2hd/tools -File | Where-Object { $_.Extension -eq '.ps1' -or $_.Name -eq 'bg2hd-locales.txt' } |
  ForEach-Object { (Get-FileHash $_.FullName).Hash + '  ' + $_.Name }
[IO.File]::WriteAllLines("$PSScriptRoot/scripts.sha256", $lines)
New-Item out -ItemType Directory -Force | Out-Null
$common='/nologo','/platform:x64','/optimize+','/deterministic+','/highentropyva+','/win32manifest:app.manifest','/codepage:65001',"/win32icon:$rel/bootstrap/BG2HD.ico"
$res=@("/resource:package/bg2hd/manifests/install-options.json,install-options.json","/resource:package/bg2hd/tools/bg2hd-locales.txt,bg2hd-locales.txt","/resource:scripts.sha256,scripts.sha256")
$refs='System','System.Core','System.Drawing','System.Windows.Forms','System.Web.Extensions' | ForEach-Object { "/reference:$_.dll" }
$src='Install-BG2HD-GUI.cs','BG2HDGuiBackend.cs','BG2HDLocalization.cs','AssemblyInfo.cs'
& $csc @common /target:winexe /out:out/Install-BG2HD-GUI.exe @res @refs @src; if($LASTEXITCODE){throw 'gui'}
Copy-Item out/Install-BG2HD-GUI.exe out/Uninstall-BG2HD-GUI.exe
Get-FileHash out/*.exe | Format-Table Hash,Path -AutoSize
