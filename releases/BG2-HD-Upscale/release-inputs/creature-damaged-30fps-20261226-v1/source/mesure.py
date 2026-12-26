"""mesure.py <rapport...> : relit chaque feuille ecrite contre l'ancienne. Poses natives inchangees au pixel et en position ; images creees inchangees hors emplacements traites ; empreinte BAM ; recul au releve ; surface des images refaites."""
import json,sys,time,collections,hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
H=Path(__file__).resolve().parent; NONE=65535
def key(q):
    y,x=np.nonzero(q['I'])
    if not len(y): return None
    S=np.s_[y.min():y.max()+1,x.min():x.max()+1]; return (int(y.min())-2*q['geometry'][3],int(x.min())-2*q['geometry'][2],hashlib.sha1(q['I'][S].tobytes()+q['F'][S].tobytes()).digest(),S[0].stop-S[0].start)
def one(x):
    import feuille as fe,cat,natif,struct,palette_compact_registry as compact
    reg,o=x; ref=o['resref']; raw,new=fe.lire(H/'shards'/o['registry']); old=cat.load(reg); A=old['cycles'];B=new['cycles']; nc=B[-1][2]; assert B[-1]==A[-1],ref; T=collections.Counter(); ko={}; kn={}
    a=lambda k:ko.setdefault(k,key(old['frames'][k])) if k not in ko else ko[k]
    b=lambda k:kn.setdefault(k,key(new['frames'][k])) if k not in kn else kn[k]
    bam=(H/'bam'/f'{ref}.BAM').read_bytes() if 'bam_sha256' in o else natif.rawbam(ref); assert 'bam_sha256' not in o or hashlib.sha256(bam).hexdigest().upper()==o['bam_sha256']; m,_=compact.expand_metadata(raw)
    if hashlib.sha256(bam).digest()!=m[40:72]: bam=(H/'bam'/f'{ref}.BAM').read_bytes()
    assert m[40:72]==hashlib.sha256(bam).digest(),ref
    fr,cyc,lk,_,_=natif.decode(bam); nf=len(fr); nat=[list(lk[s:s+n]) for n,s in cyc]; g0=o.get('groupe') or ([81,9] if o['genre'] in('personnage','equipement','arme') and ref.endswith('G1') or ref.endswith('G19') else None)
    for k,f in enumerate(fr): assert tuple(new['frames'][k]['geometry'][:4])==f[:4] or ('bam_sha256' not in o and new['frames'][k]['geometry']==old['frames'][k]['geometry']),(ref,k)
    ar=lambda q,k:int((q['frames'][k]['I']>=2).sum()); top=lambda q,k:key(q['frames'][k])
    for c in range(nc):
        assert len(A[c])==len(B[c])==len(nat[c]); z=g0 and g0[0]<=c<g0[0]+g0[1]
        for s,(p,q) in enumerate(zip(A[c],B[c])):
            n=nat[c][s]
            if NONE in(p,q): assert p==q; continue
            if q<nf: assert q==n and (a(n)==b(n)),(ref,c,s); T['natives']+=1
            elif p>=nf and a(p)==b(q): T['tenues inchangees']+=1
            else: T['tenues refaites']+=1
            if q>=nf: assert new['frames'][q]['geometry'][:4]==new['frames'][n]['geometry'][:4],(ref,c,s)
        for s,(p,q) in enumerate(zip(A[nc+c],B[nc+c])):
            if q==NONE: T['creees retirees' if p!=NONE else 'aucune']+=1; continue
            assert q>=nf and new['frames'][q]['geometry'][:4]==new['frames'][nat[c][s]]['geometry'][:4],(ref,c,s)
            if p!=NONE and a(p)==b(q): T['creees inchangees'+(' au releve' if z else '')]+=1
            else: T['creees refaites'+(' au releve' if z else '')]+=1
        if z and o['genre'] in('personnage','monstre') and ref[:3]!='MDR':
            for nm,q in(('avant',old),('apres',new)):
                t=[]
                for s in range(len(nat[c])-2,-1,-1):
                    for k in(q['cycles'][c][s],q['cycles'][nc+c][s]):
                        if k!=NONE:
                            v=(a if nm=='avant' else b)(k)
                            if v: t.append(v[0])
                if len(t)>1: d=np.diff(t); w=np.sign(t[-1]-t[0]); T[f"recul {o['genre']} {nm}"]+=int(abs(d[np.sign(d)==-w]).sum())
    return T
if __name__=='__main__':
    t=time.time(); R={}
    for p in sys.argv[1:]: R.update(json.loads((H/p).read_text()))
    T=collections.Counter()
    with ProcessPoolExecutor(12) as e:
        for x in e.map(one,R.items(),chunksize=4): T.update(x)
    print(len(R),'feuilles relues, poses natives identiques',round(time.time()-t),'s'); [print(' ',k,v) for k,v in sorted(T.items())]
