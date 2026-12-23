import os,shutil,subprocess
b=os.path.abspath('test'); 
for v in ('old','new'):
    d='\\\\?\\'+os.path.join(b,'long_'+v,'a'*90,'b'*90,'c'*40); os.makedirs(d,exist_ok=True)
    s=os.path.join(b,'run é [%s]'%v)
    for f in ('host.exe','LuaProvider.dll','InfinityLoaderCommon.dll','BG2HDOptions.dll'): shutil.copy(os.path.join(s,f),d+'\\'+f)
    open(d+'\\InfinityEngine-Enhancer.ini','w').write('ok')
    w=os.path.join(b,'cwd_'+v); os.makedirs(w,exist_ok=True); open(w+'/t.lua','w').write("print('ini', BG2HDOptions_ReadConfig())")
    r=subprocess.run([d+'\\host.exe',d+'\\BG2HDOptions.dll','x'],executable=d+'\\host.exe',cwd=w,capture_output=True,text=True); print(v,len(d),r.returncode,r.stdout.strip(),r.stderr)
