"""pose_steam.py check|install|restore : jeu Steam. Refuse si jeu ouvert, catalogue inattendu ou BAM etranger. Retour = catalogue r10 + retrait des seuls fichiers poses"""
import sys,json,hashlib,shutil,subprocess,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
H=Path(__file__).resolve().parent; G=Path("G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition"); C=G/'iee-assets/creature-sprites'; O=G/'override'; cat=C/'CreatureSprites-XN.catalog'; R10=H/'CreatureSprites-XN.catalog.r10'; NEW=H/'shards/CreatureSprites-XN.catalog'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest().upper(); rep=json.loads((H/'report.json').read_bytes()); recu=H/'steam-recu.json'
F=[(H/'bam'/f'{r}.BAM',O/f'{r}.BAM',v['bam_sha256']) for r,v in rep.items()]+[(H/'shards'/v['registry'],C/v['registry'],v['sha256']) for v in rep.values()]
def etat():
    p=subprocess.run(['powershell.exe','-NoProfile','-Command',"Get-Process Baldur,BaldurReal,InfinityLoader -ErrorAction SilentlyContinue | % Path"],capture_output=True,text=True).stdout.strip(); assert not p,'jeu ouvert : '+p
    assert sha(R10).startswith('C2A3F944') and sha(NEW).startswith('E88CA6C3')
    with ThreadPoolExecutor(8) as e: S=list(e.map(lambda f:sha(f[1])==f[2] if f[1].exists() else None,F))
    return sha(cat),S.count(None),S.count(True),S.count(False)
c,absent,ok,autre=etat(); print('catalogue',c[:8],'absents',absent,'conformes',ok,'etrangers',autre,'sur',len(F)); m=sys.argv[1]
if m=='install':
    assert autre==0 and c==sha(R10),'etat inattendu'
    pre=[str(d) for _,d,_ in F if d.exists()]; recu.write_text(json.dumps(dict(date=time.strftime('%F %T'),avant=sha(R10),apres=sha(NEW),deja_la=pre,poses=[str(d) for _,d,_ in F if str(d) not in pre]),indent=0),encoding='utf-8')
    with ThreadPoolExecutor(8) as e: list(e.map(lambda f:shutil.copyfile(f[0],f[1]),F))
    assert etat()[2]==len(F); t=cat.with_name('CreatureSprites-XN.catalog.tmp'); shutil.copyfile(NEW,t); assert sha(t)==sha(NEW); t.replace(cat)   # catalogue en dernier
    print('pose',etat())
elif m=='restore':
    assert c in(sha(R10),sha(NEW)),'catalogue inattendu'; shutil.copyfile(R10,cat); n=0; want={str(d):h for _,d,h in F}
    for d in json.loads(recu.read_bytes())['poses']:
        d=Path(d)
        if d.exists() and sha(d)==want[str(d)]: d.unlink(); n+=1
    print('retour',sha(cat)[:8],'retires',n)
