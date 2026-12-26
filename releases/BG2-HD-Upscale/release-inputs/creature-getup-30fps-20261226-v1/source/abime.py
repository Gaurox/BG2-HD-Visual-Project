"""Toutes les images creees (tables + tenues), hors armes du joueur deja refaites : surface, recul de chaque cote, coupe par le cadre. -> abime.pkl"""
import json,sys,time,pickle
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H=Path(__file__).resolve().parent
def one(o):
    import cat,natif
    if o['resref'][:2]=='WQ' and o['resref'][3:5] in('H6','ZW'): return o,None,[]
    r=cat.load(o['reg'],o['o']); F=r['frames']; cy=r['cycles']
    if not cy or cy[-1][:2]!=[65535,0xf30f]: return o,None,[]
    nc=cy[-1][2]; show,tw=cy[:nc],cy[nc:2*nc]
    try: nat,_,loop=natif.cycles(o['resref'],r); nf=len(natif.decode(natif.rawbam(o['resref']))[0])
    except Exception as e: return o,repr(e)[:90],[]
    mem={}
    def inf(k):
        if k not in mem:
            f=F[k]; I=f['I']>=2; g=f['geometry']; ys=np.flatnonzero(I.any(1)); xs=np.flatnonzero(I.any(0))
            mem[k]=(0,0,0,0,0,(0,0,0,0)) if not len(ys) else (int(I.sum()),int(xs[0])-2*g[2],int(ys[0])-2*g[3],int(xs[-1])-2*g[2],int(ys[-1])-2*g[3],(int(I[:,:2].any(1).sum()),int(I[:2].any(0).sum()),int(I[:,-2:].any(1).sum()),int(I[-2:].any(0).sum())))
        return mem[k]
    out=[]
    for c in range(nc):
        n=len(nat[c]); 
        for s in range(n):
            for ou,k in(('v',show[c][s]),('t',tw[c][s])):
                if k==65535 or k<nf: continue
                # voisines natives differentes : a = derniere pose native avant, b = premiere apres
                i=s if ou=='t' else s-1; a=nat[c][i%n]; j=s+1
                if nat[c][s]!=a and ou=='t': a=nat[c][s]
                b=nat[c][j%n]; q=0
                while b==a and q<n: j+=1; b=nat[c][j%n]; q+=1
                if 65535 in(a,b): continue
                A,B,m=inf(a),inf(b),inf(k); out.append((c,s,ou,a,b,k,A,m,B))
    return o,nf,out
if __name__=='__main__':
    t=time.time(); P=json.loads((H/'cibles.json').read_text())['armes']; J={x[1] for x in P}; ARM=set('S0 S1 S3 SC SS DD AX MC CL WH FL MS M2 F0 F1 F2 F3 FS GS HB S2 SP QS Q2 Q3 Q4 BS BW CB SL'.split()); I=[o for o in json.loads((H/'inventaire.json').read_text()) if not(o['resref'][:2]=='WQ' and o['resref'][3:5] in ARM)]
    p,q=int(sys.argv[1]),int(sys.argv[2]); I=I[p::q]; 
    with ProcessPoolExecutor(8) as e: R=list(e.map(one,I,chunksize=8))
    pickle.dump(R,open(H/f'abime-{p}.pkl','wb')); print(p,len(R),sum(len(r[2]) for r in R),'images',round(time.time()-t),'s',[ (r[0]['resref'],r[1]) for r in R if isinstance(r[1],str)][:4])
