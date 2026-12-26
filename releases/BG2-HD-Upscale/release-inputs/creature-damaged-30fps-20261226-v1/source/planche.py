"""planche <sortie> <types/couche ou resref...> : A | creee | B, pires cas, meme repere"""
import sys,pickle,json,numpy as np,cat
from PIL import Image,ImageDraw
H='.work/releve-complet-20261226-v1/'; R=pickle.load(open(H+'balayage.pkl','rb')); out=[]
def img(f,box):
    x0,y0,x1,y1=box; a=np.full((2*(y1-y0),2*(x1-x0)),40,np.uint8); w,h,x,y=f['geometry'][:4]; Y,X=2*(-y-y0),2*(-x-x0); I=f['I']; v=np.where(I>=2,(I.astype(int)*3%160+95),np.where(I==1,0,40)); a[Y:Y+I.shape[0],X:X+I.shape[1]]=v; return a
for ref in sys.argv[2:]:
    ref,*sel=ref.split(':'); C=[(m[5]/max(1,min(m[3],m[4])),reg,m) for r,reg,L,M in R if r==ref and not isinstance(L,str) for m in M if min(m[3],m[4])>150]
    C=[c for c in C if len(sel)<2 or (c[2][0],c[2][1])==(int(sel[0]),int(sel[1]))]
    if sel and sel[0]=='top': C.sort(key=lambda c:-(c[2][8]-max(c[2][6],c[2][7])))
    else: C.sort()
    if not C: print('rien',ref); continue
    q,reg,m=C[0]; r=cat.load(reg); cy=r['cycles']; nc=cy[-1][2]; c,s,n=m[:3]; K=[cy[c][s],cy[nc+c][s],cy[c][(s+1)%n]]; F=[r['frames'][k] for k in K]; g=[f['geometry'] for f in F]; box=(min(-x[2] for x in g),min(-x[3] for x in g),max(x[0]-x[2] for x in g),max(x[1]-x[3] for x in g))
    p=np.concatenate([np.pad(img(f,box),2,constant_values=255) for f in F],1); im=Image.fromarray(p); im.thumbnail((620,300)); o=Image.new('L',(630,320),0); o.paste(im,(4,16)); ImageDraw.Draw(o).text((4,2),f'{ref} c{c} s{s} surface {q:.2f} sommet {m[6]}/{m[8]}/{m[7]}',fill=255); out.append(o)
P=Image.new('L',(1260,320*((len(out)+1)//2))); [P.paste(o,((i%2)*630,(i//2)*320)) for i,o in enumerate(out)]; P.save(H+sys.argv[1])
