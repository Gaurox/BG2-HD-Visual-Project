"""planche : pose native A | image d'avant | image refaite | pose native B, pires cas"""
import sys,json,pickle,random,numpy as np
from PIL import Image,ImageDraw
from pathlib import Path
import cat,feuille as fe; from juge import charge,juge
H=Path(__file__).resolve().parent; rep=json.loads((H/sys.argv[1]).read_text()); random.seed(int(sys.argv[3])); out=[]; R={r[0]['reg']:r for r in charge() if r[0]['reg'] in rep}
def img(f,b):
    a=np.full((2*(b[3]-b[1]),2*(b[2]-b[0])),40,np.uint8); w,h,x,y=f['geometry'][:4]; Y,X=2*(-y-b[1]),2*(-x-b[0]); I=f['I']; a[Y:Y+I.shape[0],X:X+I.shape[1]]=np.where(I>=2,I.astype(int)*3%160+95,np.where(I==1,0,40)); return a
for ref in sys.argv[4:]:
    reg,v=random.choice([(a,b) for a,b in rep.items() if b['resref']==ref]); old=cat.load(reg); _,new=fe.lire(H/'shards'/v['registry']); nc=new['cycles'][-1][2]
    J=[x for x in R[reg][2] if juge(x)]; x=random.choice(J); c,s,ou=x[:3]; i=c if ou=='v' else nc+c; kn=new['cycles'][i][s]; F=[old['frames'][x[3]],old['frames'][x[5]],None if kn==65535 else new['frames'][kn],old['frames'][x[4]]]
    g=[f['geometry'] for f in F if f]; b=(min(-z[2] for z in g),min(-z[3] for z in g),max(z[0]-z[2] for z in g),max(z[1]-z[3] for z in g)); p=np.concatenate([np.pad(img(f,b) if f else np.full((2*(b[3]-b[1]),2*(b[2]-b[0])),90,np.uint8),2,constant_values=255) for f in F],1); im=Image.fromarray(p); im.thumbnail((620,210)); o=Image.new('L',(630,232),0); o.paste(im,(4,16)); ImageDraw.Draw(o).text((4,2),f'{ref} c{c} s{s} {ou}',fill=255); out.append(o)
P=Image.new('L',(1260,232*((len(out)+1)//2))); [P.paste(o,((i%2)*630,(i//2)*232)) for i,o in enumerate(out)]; P.save(H/sys.argv[2])
