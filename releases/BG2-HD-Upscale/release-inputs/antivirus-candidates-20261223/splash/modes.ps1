$f="$PSScriptRoot/fixture"; $x="$PSScriptRoot/out/BG2HD-Splash.exe"
function Go($n,$exe,$a,$marker){ Remove-Item "$f/*-ran.txt" -ErrorAction SilentlyContinue; $h=@{FilePath=$exe;PassThru=$true}; if($a){$h.ArgumentList=$a}; $p=Start-Process @h; $null=$p.Handle; $ok=$p.WaitForExit(8000); "$n fini=$ok code=$(if($ok){$p.ExitCode}) chargeur=$(Test-Path "$f/$marker")"; if(!$ok){$p.Kill()} }
Copy-Item $x "$f/Baldur.exe" -Force
Go 'Baldur.exe' "$f/Baldur.exe" $null 'InfinityLoader-ran.txt'
Go 'arguments' $x "`"$f`" `"$f/BG2HD-Startup.png`"" 'InfinityLoader-ran.txt'
Go '--primary' $x "`"$f`" `"$f/BG2HD-Startup.png`" --primary" 'InfinityLoader-ran.txt'
Rename-Item "$f/BG2HD-Startup.png" b.png; Go 'sans banniere' "$f/Baldur.exe" $null 'InfinityLoader-ran.txt'; Rename-Item "$f/b.png" BG2HD-Startup.png
Move-Item "$f/InfinityLoader.exe" "$f/InfinityLoader-Console.exe"; Copy-Item $x "$f/InfinityLoader.exe"
Go 'remplace le chargeur' "$f/InfinityLoader.exe" $null 'InfinityLoader-Console-ran.txt'
Remove-Item "$f/InfinityLoader.exe","$f/InfinityLoader-Console.exe"
$p=Start-Process "$f/Baldur.exe" -PassThru; Start-Sleep 2; $p.Refresh(); "chargeur absent : dialogue=$($p.MainWindowTitle)"; Stop-Process -Id $p.Id
(Get-Item $x).VersionInfo | fl CompanyName,LegalCopyright,Language,FileDescription
