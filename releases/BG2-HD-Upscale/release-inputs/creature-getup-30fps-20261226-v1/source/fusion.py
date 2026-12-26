"""report-corps/armes (par resref) -> report-releve.json {ancien fichier : feuille}, oracle-releve.txt"""
import json
from pathlib import Path
H=Path(__file__).resolve().parent; C=json.loads((H/'cibles.json').read_text()); co={k:v for i in range(3) for k,v in json.loads((H/f'report-corps-{i}.json').read_text()).items()}; (H/'report-corps.json').write_text(json.dumps(co,indent=1)); ar=json.loads((H/'report-armes.json').read_text()); ora={k:v for i in range(3) for k,v in json.loads((H/f'oracle-corps-{i}.json').read_text()).items()}; out=json.loads((H/'report-monstres.json').read_text()); O=[(H/'oracle-monstres.txt').read_text()]
la={}; [la.setdefault(l.split(' ',2)[1],[]).append(l) for l in (H/'oracle-armes.txt').read_text().splitlines()]; manque=[]
for reg,r,an in C['corps']:
    if r not in co: manque.append(r); continue
    out[reg]=dict(co[r],resref=r,anim=an,genre='personnage' if r[0]=='C' else 'equipement'); O.append(''.join(l+'\n' for l in ora[r].replace('@',an[2:]).splitlines() if ' 65535 ' not in l))
for reg,r,an in C['armes']: out[reg]=dict(ar[r],resref=r,anim=an,genre='arme'); O.append(''.join(l.replace('@',an[2:],1)+'\n' for l in la[r] if ' 65535 ' not in l))
(H/'report-releve.json').write_text(json.dumps(out,indent=1)); (H/'oracle-releve.txt').write_text(''.join(O),encoding='ascii',newline='\n'); import collections; print(len(out),collections.Counter(v['genre'] for v in out.values()),'non interpolees, laissees :',manque)
