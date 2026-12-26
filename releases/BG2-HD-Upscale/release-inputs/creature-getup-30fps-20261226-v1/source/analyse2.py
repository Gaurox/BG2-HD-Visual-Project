import pickle,json,collections,re
H='.work/releve-complet-20261226-v1/'; T=json.load(open(H+'types.json')); I={(o['resref'],o['reg']):o for o in json.load(open(H+'inventaire.json'))}; R=pickle.load(open(H+'balayage.pkl','rb'))
def couche(f,ref):
    x=ref[4:]
    if f=='monster_icewind': return 'corps' if re.fullmatch(r'(A[1-9]|CA|DE|GH|GU|S[CDLP]|TW|WK)E?',x) else 'arme'
    if f=='monster': return 'corps' if re.fullmatch(r'G[12][1-6]?|SPIN',x) or re.fullmatch(r'(A[1-9]|CA|DE|GH|GU|S[CDLP]|TW|WK)E?',x) else 'arme'
    return 'corps'
if __name__=='__main__':
    S=collections.defaultdict(collections.Counter); D=collections.defaultdict(collections.Counter); an={}
    for ref,reg,L,M in R:
        if isinstance(L,str): continue
        o=I[ref,reg]; f=o['types'][0]; k=couche(f,ref); an.setdefault(ref[:4],sorted({T['name'][a] for a in o['an']}))
        for c,s,n,a,b,m,ta,tb,tm,iou in M:
            lo=min(a,b)
            if lo<60: continue
            q=m/lo; e=S[f,k]; e['n']+=1; e['<75']+=q<.75; e['<50']+=q<.5; e['<25']+=q<.25
            if q<.75: D[f,k,ref[:4]][ref[4:]]+=1
    for k,v in sorted(S.items()): print(k,dict(v))
    for z in('corps','arme'):
        print('==',z); 
        for k,v in sorted(((k,v) for k,v in D.items() if k[1]==z),key=lambda x:-sum(x[1].values()))[:26]: print(' ',k[0],k[2],an[k[2]][:2] if k[0]!='character' else '',sum(v.values()),v.most_common(5))
