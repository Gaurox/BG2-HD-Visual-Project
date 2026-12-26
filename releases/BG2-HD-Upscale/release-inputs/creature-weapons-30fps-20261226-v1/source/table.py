"""Table de gestes : main, sens, raccourci par (taille, animation, direction, slot), votes de TOUTES les armes. Rien par arme."""
import numpy as np,json,sys,pickle,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import lames,rot,natif
B=Path(__file__).parent/'gestes'; B.mkdir(exist_ok=True)
W1=['S0','S1','S3','SC','SS','DD','AX','MC','CL','WH','FL','MS','M2','F0','F1','F2','F3','FS']; W2=['GS','HB','S2','SP','QS','Q2','Q3','Q4']
A1=['A1','A3','A5','A7','A8','A9','OA7','OA8','OA9','G1','OG1']; A2=['A2','A4','A6','G1']
wrap=rot.wrap
import os; KG=float(os.environ.get('KG',30)); KM=float(os.environ.get('KM',2)); KE=float(os.environ.get('KE',40))
def pts(f):
    I=f['I']; w,h,cx,cy,_=f['geometry']; y,x=np.nonzero(I>=2); return np.stack([x-2*cx+.5,y-2*cy+.5],1)
def job(a):
    size,fam,act=a; W=W1 if fam==1 else W2; t0=time.time(); R={}; seen={}; dup=[]; HO=set(); LO=set()
    for w in W:
        ref=f'WQ{size}{w}{act}'
        if (lames.P/'per-ref'/f'{ref}.json').exists():
            r=lames.load(ref)
            if r:
                nat,ho,lo=natif.cycles(ref,r); HO|=ho; LO|=lo; r['cycles'][:len(nat)]=nat
                sig=hash(b''.join(bytes(str(f['geometry']),'ascii')+(f['I']>=2).tobytes() for f in r['frames'][:135]))   # uniq : memes formes = un seul vote
                if sig not in seen: R[w]=r; seen[sig]=w
                else: dup.append(w+'='+seen[sig])
    shapes={w:[len(r['cycles'][c]) for c in range(r['cycles'][-1][2])] for w,r in R.items()}; ref0=max(set(map(tuple,shapes.values())),key=list(map(tuple,shapes.values())).count)
    ok=[w for w in R if tuple(shapes[w])==ref0]; T=[]; X={w:{} for w in ok}
    def ax(w,k):
        if k not in X[w]:
            p=pts(R[w]['frames'][k])
            if len(p)<=12: X[w][k]=None
            else:
                c=p.mean(0); u,s,v=np.linalg.svd(p-c,full_matrices=False); d=v[0]; t=(p-c)@d; e=lambda q:p[np.abs(t-q)<=3].mean(0); X[w][k]=dict(P=e(t.min()),Q=e(t.max()),d=d,el=1-s[1]/max(s[0],1e-6),L=float(np.ptp(t)),n=len(p),c=c)
        return X[w][k]
    Lmax={w:np.percentile([z['L'] for k in set(k for c in range(len(ref0)) for k in R[w]['cycles'][c]) if (z:=ax(w,k))] or [1],98) for w in ok}
    for c in range(len(ref0)):
        cy=[]; 
        for s in range(ref0[c]):
            acc=np.zeros((256,256),np.int16); n=0; q={}
            for w in ok:
                k=R[w]['cycles'][c][s]; z=ax(w,k)
                if z is None: continue
                I,_=rot.place(R[w]['frames'][k]); m=I>=2; acc+=(m[::2,::2]|m[1::2,1::2]); n+=1; q[w]=z
            if n<3: cy.append(None); continue
            k=acc.max(); y,x=np.nonzero(acc>=max(2,k-1)); H=np.array([2*x.mean()+1-rot.C,2*y.mean()+1-rot.C]); spread=float(np.hypot(2*x.std(),2*y.std()))
            # axe : vote double angle pondere par l'allongement et la longueur visible
            v=0j; m=0.; fr=[]
            for w,z in q.items():
                if w in('FL',): continue
                v+=z['el']**2*z['L']*np.exp(2j*np.arctan2(z['d'][1],z['d'][0]))
            th=np.angle(v)/2; d=np.array([np.cos(th),np.sin(th)]); wt=sum(z['el']**2*z['L'] for w,z in q.items() if w!='FL')
            for w,z in q.items():
                e=(z['P']-H)@d,(z['Q']-H)@d; m+=max(e)+min(e); fr.append(z['L']/Lmax[w])
            # sens : le bout poignee est commun a toutes les armes, le bout pointe suit leur longueur
            ws=[w for w in q if w not in('FL','QS')]; Lw=np.array([Lmax[w] for w in ws]); Lc=Lw-Lw.mean(); E=0.
            if len(ws)>=4 and Lc.std()>4:
                hi=np.array([max(q[w]['P']@d,q[w]['Q']@d) for w in ws]); lo=np.array([min(q[w]['P']@d,q[w]['Q']@d) for w in ws]); E=float((hi@Lc+lo@Lc)/(Lc@Lc)*Lc.std())
            # deux mains : la grosse tete du baton GS vote pour le bout pointe
            G=0.
            if fam==2 and 'GS' in q and q['GS']['L']>=20: z=q['GS']; G=float((z['c']-(z['P']+z['Q'])/2)@d)
            cy.append(dict(G=G,E=E,H=H,th=float(np.degrees(th)),m=float(m),fr=float(np.median(fr)),votes=int(k),n=n,spread=spread,agree=float(abs(v)/max(wt,1e-6))))
        # sens : continuite + preuve cumulee des armes (px * 3 deg / nb)
        i=0
        while i<len(cy):
            if cy[i] is None: i+=1; continue
            e=i
            while e<len(cy) and cy[e]: e+=1
            g=list(range(i,e)); A=[cy[j]['th'] for j in g]; km,ke=(KM,KE) if fam==1 else (float(os.environ.get('KM2',0)),float(os.environ.get('KE2',-40))); V=[km*cy[j]['m']/cy[j]['n']+ke*cy[j]['E']+KG*cy[j]['G'] for j in g]; U=[(max(0,-v),max(0,v)) for v in V]; TT=lambda n,u,v:min(150,abs(wrap(A[n]+180*v-A[n-1]-180*u)))
            F=[list(U[0])]
            for n in range(1,len(g)): F.append([U[n][v]+min(F[-1][u]+TT(n,u,v) for u in(0,1)) for v in(0,1)])
            Rr=[[0,0]]
            for n in range(len(g)-1,0,-1): Rr.insert(0,[min(Rr[0][v]+U[n][v]+TT(n,u,v) for v in(0,1)) for u in(0,1)])
            for n,j in enumerate(g):
                a0,a1=F[n][0]+Rr[n][0],F[n][1]+Rr[n][1]; cy[j]['conf']=abs(a0-a1)
                if a1<a0: cy[j]['th']=float(wrap(cy[j]['th']+180))
            i=e
        T.append(cy)
    pickle.dump(T,open(B/f'{size}{fam}{act}.pkl','wb')); pickle.dump((HO,LO),open(B/f'{size}{fam}{act}.meta','wb')); f=[z for c in T for z in c if z]
    return a,len(ok),[w for w in R if w not in ok]+dup,len(f),np.mean([z['spread'] for z in f]),np.mean([z['agree'] for z in f]),sum(z['conf']<60 for z in f),time.time()-t0
if __name__=='__main__':
    J=[(s,f,a) for s in 'SMNL' for f,A in((1,A1),(2,A2)) for a in A if 'G1' not in a] if len(sys.argv)>1 else [(s,1,a) for s in 'SMNL' for a in A1]+[(s,2,a) for s in 'SMNL' for a in A2]; t=time.time()
    with ProcessPoolExecutor(10) as ex:
        for o in ex.map(job,J): print(*o[0],'armes',o[1],'ecartees',o[2],'poses',o[3],f'main ±{o[4]:.1f}px accord {o[5]:.2f} douteuses {o[6]} {o[7]:.0f}s',flush=True)
    print('total',round(time.time()-t),'s')
