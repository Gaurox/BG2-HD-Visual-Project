"""controle.py <dossier de preuves> : une seule prise de 10 s, douze armes a la fois, sur la copie d'essai"""
import sys,time,subprocess,shutil,re,ctypes,os
from ctypes import wintypes
from pathlib import Path
import numpy as np
R=Path('G:/AI/BG2_Upscale'); T=R/'releases/BG2-HD-Upscale/tools'; H=Path('G:/AI/BG2_Upscale/.work/releve-complet-20261226-v1'); sys.path.insert(0,str(T))
import compat_express_run as run
ui=run.ui; G=R/'backups/compat-tests/r3-mods/R10/game'; E=Path(sys.argv[1]).resolve(); assert not E.exists(); assert not (G/'steam_appid.txt').exists()
def ps(s): return subprocess.run(['powershell.exe','-NoProfile','-Command',s],capture_output=True,text=True).stdout
SEL="Get-Process Baldur,BaldurReal,InfinityLoader -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '"+str(G).replace('/','\\')+"\\*' }"
assert not ps("Get-Process Baldur,BaldurReal,InfinityLoader -ErrorAction SilentlyContinue | % Id").strip(),'un jeu est deja ouvert'
user,gdi=ctypes.windll.user32,ctypes.windll.gdi32
for f in(user.GetDC,gdi.CreateCompatibleDC,gdi.CreateCompatibleBitmap,gdi.SelectObject): f.restype=ctypes.c_void_p
class BI(ctypes.Structure): _fields_=[('a',wintypes.DWORD),('w',ctypes.c_long),('h',ctypes.c_long),('p',wintypes.WORD),('b',wintypes.WORD),('c',wintypes.DWORD),('s',wintypes.DWORD),('x',ctypes.c_long),('y',ctypes.c_long),('u',wintypes.DWORD),('i',wintypes.DWORD)]
def grab(x,y,w,h,sec):
    v=ctypes.c_void_p; s=user.GetDC(None); d=gdi.CreateCompatibleDC(v(s)); b=gdi.CreateCompatibleBitmap(v(s),w,h); gdi.SelectObject(v(d),v(b)); bi=BI(40,w,-h,1,32,0,0,0,0,0,0); out=[]; ts=[]; last=None; t0=time.perf_counter(); n=0
    while (t:=time.perf_counter()-t0)<sec:
        gdi.BitBlt(v(d),0,0,w,h,v(s),x,y,0x00CC0020); a=np.empty((h,w,4),np.uint8); gdi.GetDIBits(v(d),v(b),0,h,a.ctypes.data_as(v),ctypes.byref(bi),0); n+=1
        if last is None or not np.array_equal(a,last): out.append(a[...,2::-1].copy()); ts.append(t); last=a
    gdi.DeleteObject(v(b)); gdi.DeleteDC(v(d)); user.ReleaseDC(None,v(s)); return np.stack(out),np.array(ts),n
for a,b in(('compat-express-r3.lua','M_QAEXP.lua'),('compat-branches-r3.lua','M_QAEXT.lua')): shutil.copyfile(T/a,G/'override'/b)
shutil.copyfile(H/os.environ.get('LUA','M_QATTA.lua'),G/'override/M_QATTA.lua')
ui.TITLE=re.search(r'engine_name = "([^"]+)"',(G/'engine.lua').read_text(encoding='utf-8',errors='replace'))[1]; run.still_camera(Path.home()/'Documents'/ui.TITLE/'Baldur.lua')
try:
    subprocess.Popen([str(G/'Baldur.exe')],cwd=G); time.sleep(float(os.environ.get('ATTENTE','28')))
    r=run.Route(G,E); t=time.time(); r.seed(); r.command('state'); r.command('arena','AR1100'); print('arene',round(time.time()-t),'s',flush=True)
    def lua(s,mark=None):
        run.console(s); 
        if mark: r.expect(mark,limit=10)
    lua('BG2HDT_Create()','BG2HD_TTA create'); time.sleep(2); lua('BG2HDT_Arm()','BG2HD_TTA arm='); time.sleep(2.5); ui.tap(0x09); time.sleep(.3); r.screenshot('00-arme')
    x0,y0,x1,y1=ui.window_rect(); W,H2=int((x1-x0)*float(os.environ.get('LARG','.66'))),int((y1-y0)*float(os.environ.get('HAUT','.5'))); cx,cy=(x0+x1)//2,(y0+y1)//2-int((y1-y0)*.06)
    lua('BG2HDT_Go()','BG2HD_TTA go'); F,ts,n=grab(cx-W//2,cy-H2//2,W,H2,float(os.environ.get('SEC','8'))); np.savez(E/'prise.npz',F=F,t=ts); print('prise',F.shape,'/',n,flush=True)
    r.screenshot('01-fin'); lua('BG2HDT_Check()','BG2HD_TTA check'); print('total',round(time.time()-t),'s apres le lancement')
except Exception:
    from PIL import ImageGrab; E.mkdir(exist_ok=True); im=ImageGrab.grab(); im.thumbnail((1280,720)); im.save(E/'echec.png'); raise
finally:
    ps(SEL+' | ForEach-Object { if($_.MainWindowHandle -ne 0){[void]$_.CloseMainWindow()} }; Start-Sleep 4; '+SEL+' | Stop-Process -Force'); print('restants',repr(ps(SEL+' | % Id').strip()))
    for n in('InfinityEngine-Enhancer.log','InfinityLoader-startup.log'):
        if E.exists(): shutil.copy2(G/n,E/n)
