import json,collections,time
import lames,natif,palette_compact_registry as compact,tempfile
from pathlib import Path
o=json.load(open(lames.Path(__file__).resolve().parent/'wp.json')); 
def load(ref):
    with tempfile.TemporaryDirectory() as t: l=Path(t)/'x.registry'; l.write_bytes(compact.expand((lames.G/o[ref]['registry']).read_bytes())); return lames.registry.inspect(l,include_frames=True)['resources'][0]
for ref in('WPMS3A1','WPMS3A1E','WPMS3G1','WPMS3G1E','WPMS3W2','WPMSPA2','WPMBWSA','WPMF2A1','WPMSCA1'):
    if ref not in o: print(ref,'absent'); continue
    r=load(ref); nat,ho,lo=natif.cycles(ref,r); T=natif.tenues(nat,lo); a=[(r['frames'][k]['I']>=2).sum() for k in range(len(r['frames']))]; n=len(nat); C=collections.Counter()
    for c in range(n):
        for s,m in enumerate(r['cycles'][n+c]):
            if m!=65535: q=a[m]/max(1,min(a[nat[c][s]],a[nat[c][(s+1)%len(nat[c])]])); C['mid']+=1; C['<50%']+=q<.5
    print(ref,'cycles',n,[len(x) for x in nat][:10],'frames',len(a),dict(C),'tenues',len(ho),len(T),len(ho-T),'boucles',sorted(lo),'compression',(lames.G/o[ref]['registry']).read_bytes()[8:16].hex())
