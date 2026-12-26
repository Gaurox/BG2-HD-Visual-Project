import pickle,sys,collections
H='.work/releve-complet-20261226-v1/'; sys.path.insert(0,H)
from analyse2 import couche
def juge(x):
    """motifs d'une image creee abimee"""
    c,s,ou,a,b,k,A,m,B=x; lo=min(A[0],B[0]); r=[]
    if lo<40: return r
    if m[0]<.7*lo: r.append('perdue')
    if m[0]:
        for i,g in((1,1),(2,1),(3,-1),(4,-1)):
            d=(m[i]-max(A[i],B[i]))*g if g>0 else (min(A[i],B[i])-m[i])
            if d>6 and m[5][i-1]>max(4,A[5][i-1],B[5][i-1])+3: r.append('coupee')
            elif i==2 and d>max(12,.12*(max(A[4],B[4])-min(A[2],B[2]))): r.append('sommet')
    return r
def charge(): return [r for p in(0,1) for r in pickle.load(open(H+f'abime-{p}.pkl','rb')) if r[1] is not None]
if __name__=='__main__':
    S=collections.defaultdict(collections.Counter); E=collections.defaultdict(list); err=collections.Counter()
    for o,nf,L in charge():
        if isinstance(nf,str): err[nf[:40]]+=1; continue
        t=o['types'][0]; k=(t,'equip' if o['resref'][:2] in('WQ','WP') else couche(t,o['resref'])); e=S[k]
        for x in L:
            e['n']+=1; r=set(juge(x))
            for z in r: e[z]+=1
            if r: e['total']+=1; E[k,min(r)].append((x[7][0]/max(1,min(x[6][0],x[8][0])),o['resref'],x[0],x[1]))
    for k,v in sorted(S.items()): print(k,dict(v),round(100*v['total']/v['n'],2),'%')
    print(err)
    import random; random.seed(3)
    for k in sorted(E): print(k,len(E[k]),[f'{r}:{c}:{s}' for _,r,c,s in random.sample(E[k],min(4,len(E[k])))])
