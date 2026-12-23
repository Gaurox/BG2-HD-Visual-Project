param($p)
Add-Type -AssemblyName System.Drawing
Add-Type 'using System;using System.Runtime.InteropServices;public static class N{[DllImport("user32.dll")]public static extern bool PrintWindow(IntPtr h,IntPtr d,uint f);[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,int[] r);}'
foreach($e in 'Install-BG2HD-GUI.exe','Uninstall-BG2HD-GUI.exe'){ $q=Start-Process (Join-Path $p $e) -PassThru; Start-Sleep 6; $q.Refresh(); "$e exited=$($q.HasExited) code=$(if($q.HasExited){$q.ExitCode}) title=$($q.MainWindowTitle)"
 $r=New-Object int[] 4; [void][N]::GetWindowRect($q.MainWindowHandle,$r); $b=New-Object Drawing.Bitmap ($r[2]-$r[0]),($r[3]-$r[1]); $g=[Drawing.Graphics]::FromImage($b); $d=$g.GetHdc(); [void][N]::PrintWindow($q.MainWindowHandle,$d,2); $g.ReleaseHdc($d); $b.Save("$PSScriptRoot/$e.png"); if(!$q.HasExited){Stop-Process -Id $q.Id}; Start-Sleep 1 }
