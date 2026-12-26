"""Images creees abimees : armes des monstres redessinees (recalage), sinon image retiree (la pose native reste affichee). Part des feuilles deja corrigees au releve."""
import json,sys,time,pickle,collections
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H=Path(__file__).resolve().parent; NONE=65535
def one(x):
    import feuille as fe,natif,lames,recal_seg
    o,path,mode,todo,rec,bes=x; ref=o['resref']; raw,q=fe.lire(path); cy=q['cycles']; nc=cy[-1][2]; show,tw=[list(c) for c in cy[:nc]],[list(c) for c in cy[nc:2*nc]]; bam0=natif.decode(natif.rawbam(ref)); nat,hold,_=natif.cycles(ref,q,bam0); nf=len(bam0[0]); new=[]; memo={}; st=collections.Counter()
    for c,s,ou,a,b in todo:
        L=show if ou=='v' else tw
        if L[c][s]==NONE or L[c][s]<nf: st['deja retiree']+=1; continue
        im=None
        if rec is not None and (a,b) in rec:
            t=.5 if ou=='v' or (c,(s+1)%len(nat[c])) not in hold and (c,s) not in hold else .25 if (c,(s+1)%len(nat[c])) in hold else .75; key=(a,b,t,nat[c][s],ou)
            if key not in memo:
                S,A,B=recal_seg.seg(rec[a,b],t); na,nb=((q['frames'][k]['I']>=2).sum() for k in(a,b)); f=na>=nb if abs(na-nb)>.15*max(na,nb) else t<=.5
                I,F,(x0,y0)=recal_seg.geste.warp(q['frames'][a if f else b],dict(P=S[0],Q=S[1]),*(A if f else B)); m=I>=2; memo[key]=None
                if m.sum()>=.6*min(na,nb):
                    I=np.where(m,I,0).astype(np.uint8); F=np.where(m,F,0).astype(np.uint8); y,xx=np.nonzero(m); Z=np.s_[y.min():y.max()+1,xx.min():xx.max()+1]; new.append((nat[c][s],int(x0+xx.min()),int(y0+y.min()),I[Z],F[Z])); memo[key]=-len(new)
            im=memo[key]
        if im is None: L[c][s]=nat[c][s] if ou=='v' else NONE; st['retiree']+=1
        else: L[c][s]=im; st['redessinee']+=1
    if not st['retiree']+st['redessinee']: return o,None,None,dict(st)
    if new: r,ora=fe.refait(ref,raw,q,bam0,nat,show,tw,new,besoin=bes)
    else: r,ora=fe.allege(raw,show,tw)
    return o,dict(r,resref=ref,anim=o['an'][0],old=o['reg'],genre=mode,**st),''.join(f"{o['an'][0][2:]} {ref} {c} {s} {k} {t}\n" for c,s,k,t in ora),dict(st)
def assemble(R):
    """tuiles d'une meme creature jugees ensemble"""
    import re; from juge import juge; G=collections.defaultdict(list)
    for o,nf,L in R:
        ref=o['resref']; t=o['types'][0]; v=o['an'][0] if t!='multi_new' or ref[:4]=='MDEM' else o['reg']
        k=(o['an'][0],ref[:5]+'?'+ref[6:] if ref[:3]=='MDR' else ref[:6]+'?'+ref[7:]); [G[k,x[0],x[1],x[2]].append((o,x)) for x in L]
    out=collections.defaultdict(list); S=collections.Counter()
    for k,v in G.items():
        def U(i):
            T=[x[i] for _,x in v if x[i][0]]
            return (0,0,0,0,0,(0,)*4) if not T else (sum(z[0] for z in T),min(z[1] for z in T),min(z[2] for z in T),max(z[3] for z in T),max(z[4] for z in T),(0,)*4)
        S['images']+=1
        if juge((0,0,0,0,0,0,U(6),U(7),U(8))): S['abimees']+=1; [out[o['reg'],o['resref']].append((*x[:5],)) for o,x in v]
    return out,S
if __name__=='__main__':
    sys.path.insert(0,str(H)); from juge import charge,juge; from analyse2 import couche; import lames
    t=time.time(); R=charge(); MO=json.loads((H/'report-monstres.json').read_text()); CO=json.loads((H/'report-corps.json').read_text()) if (H/'report-corps.json').exists() else {}; RE=pickle.load(open(H/'recal-m.pkl','rb')); T=[r for r in R if r[0]['types'][0] in('multi_new','monster_quadrant')]; TU,S=assemble(T); print('tuiles assemblees',dict(S),flush=True); W=[]
    for o,nf,L in R:
        ref,ty=o['resref'],o['types'][0]
        if ref[:2]=='WQ' and ref in CO or ref in CO: path=H/'shards'/CO[ref]['registry']
        elif o['reg'] in MO: path=H/'shards'/MO[o['reg']]['registry']
        else: path=lames.G/o['reg']
        if ty in('multi_new','monster_quadrant'): todo=TU.get((o['reg'],ref),[])
        else: todo=[x[:5] for x in L if juge(x)]
        if ref in CO: todo=[x for x in todo if not 81<=x[0]<90]
        if todo: W.append((o,path,'arme' if o['reg'] in RE else 'corps',todo,RE.get(o['reg']),None))
    if len(sys.argv)>1: W=[w for w in W if w[0]['resref'][:4] in sys.argv[1:]]
    W.sort(key=lambda w:-len(w[3])); print(len(W),'feuilles a reparer',round(time.time()-t),'s',flush=True); rep={}; O=[]; C=collections.defaultdict(collections.Counter)
    par=collections.Counter(w[0]['resref'] for w in W if w[0]['reg'] in RE); D=[w for w in W if par[w[0]['resref']]>1]; bes={}   # meme BAM pour plusieurs feuilles : marge commune
    for w in D:
        for k,u in one(w)[1]['besoin'].items(): B=bes.setdefault(w[0]['resref'],{}); v=B.get(k,u); B[k]=(min(u[0],v[0]),min(u[1],v[1]),max(u[2],v[2]),max(u[3],v[3]))
    W=[(*w[:5],bes.get(w[0]['resref'])) for w in W]; print(len(D),'feuilles a BAM commun',list(bes),flush=True)
    with ProcessPoolExecutor(12) as p:
        for o,r,ora,st in p.map(one,W,chunksize=4):
            for k,v in st.items(): C[o['types'][0]+(' arme' if o['reg'] in RE else '')][k]+=v
            if r: r.pop('besoin',None); rep[o['reg']]=r; O.append(ora)
    B={}
    for v in rep.values():
        if 'bam_sha256' in v: assert B.setdefault(v['resref'],v['bam_sha256'])==v['bam_sha256'],v['resref']
    n='-essai' if len(sys.argv)>1 else ''; (H/f'report-repare{n}.json').write_text(json.dumps(rep,indent=1)); (H/f'oracle-repare{n}.txt').write_text(''.join(O),encoding='ascii',newline='\n'); print(len(rep),'feuilles',round(time.time()-t),'s',*C.items(),sep='\n'); print('octets',sum(v['bytes'] for v in rep.values()),'BAM',sum('bam_bytes' in v for v in rep.values()),sum(v.get('bam_bytes',0) for v in rep.values()),'cadre max',max([v['cadre_max'] for v in rep.values() if 'cadre_max' in v] or [0]),'avant',max([v['avant_max'] for v in rep.values() if 'avant_max' in v] or [0]))
