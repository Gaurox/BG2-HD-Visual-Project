Add-Type @'
using System;using System.Text;using System.Collections.Generic;using System.Runtime.InteropServices;
public static class W{public delegate bool P(IntPtr h,IntPtr l);[DllImport("user32.dll")]public static extern bool EnumWindows(P p,IntPtr l);[DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern int GetClassNameW(IntPtr h,StringBuilder s,int n);[DllImport("user32.dll")]static extern bool IsWindowVisible(IntPtr h);[DllImport("user32.dll")]static extern bool GetWindowRect(IntPtr h,int[] r);[DllImport("user32.dll")]static extern uint GetWindowThreadProcessId(IntPtr h,out uint p);
public static List<string> L(int[] pids){var o=new List<string>();EnumWindows((h,l)=>{uint p;GetWindowThreadProcessId(h,out p);if(Array.IndexOf(pids,(int)p)>=0){var s=new StringBuilder(99);GetClassNameW(h,s,99);var r=new int[4];GetWindowRect(h,r);o.Add(p+" "+s+" visible="+IsWindowVisible(h)+" "+string.Join(",",r));}return true;},IntPtr.Zero);return o;}}
'@
$p=Start-Process "$PSScriptRoot/fixture/Baldur.exe" -PassThru; $null=$p.Handle; Start-Sleep 2
$l=@(Get-Process InfinityLoader -ErrorAction SilentlyContinue|? Path -like "$PSScriptRoot*"); [W]::L(@($p.Id)+@($l.Id)); "loader window handle: $($l.MainWindowHandle)"
Start-Sleep 5; $q=[W]::L(@($p.Id)); "apres echec loader :"; $q
Stop-Process -Id $p.Id -ErrorAction SilentlyContinue
