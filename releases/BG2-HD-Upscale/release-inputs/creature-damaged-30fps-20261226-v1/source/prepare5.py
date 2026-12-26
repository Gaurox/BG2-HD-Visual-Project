import json
W='.work/releve-complet-20261226-v1/'; A=json.load(open(W+'report-releve.json')); B=json.load(open(W+'report-repare.json')); O={}
for k,v in B.items(): O[A[k]['registry'] if k in A else k]=dict(v,origine=k)
json.dump(O,open(W+'report-abime.json','w'),indent=1)
C={k:dict(v,groupe=A[k].get('groupe'),genre=A[k]['genre']) if k in A else dict(v,genre='autre') for k,v in B.items()}
for k in C:
    if C[k].get('groupe') is None: C[k].pop('groupe',None)
K=list(C)
for i in range(2): json.dump({k:C[k] for k in K[i::2]},open(W+f'relit-{i}.json','w'))
