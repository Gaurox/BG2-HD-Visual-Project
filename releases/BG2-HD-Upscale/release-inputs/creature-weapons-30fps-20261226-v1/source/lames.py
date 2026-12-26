import json,sys,tempfile,collections,pickle
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
import palette_compact_registry as compact, palette_partner_registry as registry
import run_creature_sprite_x2 as _reg; _LIM=_reg.MAX_REGISTRY_BYTES_BY_SCALE; _LIM[2]=max(_LIM[2],1<<29)   # lecteur d'essai seulement
P=Path('.work/character-rife-pack-20261215-v1'); H=Path('.work/character-rife-pack-holds-20261215')
G=Path("G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition/iee-assets/creature-sprites")
def load(ref):
    for run in (H,P):
        j=run/'per-ref'/f'{ref}.json'
        if j.exists():
            o=json.loads(j.read_bytes()).get('output')
            if o and (G/o['registry']).exists(): break
    else: return None
    with tempfile.TemporaryDirectory() as t:
        leaf=Path(t)/'x.registry'; leaf.write_bytes(compact.expand((G/o['registry']).read_bytes()))
        r=registry.inspect(leaf,include_frames=True)['resources'][0]
    return r
def slots(r):
    cyc=r['cycles']; assert cyc[-1][:2]==[65535,0xf30f]; n=cyc[-1][2]
    area=[int((f['I']>=2).sum()) for f in r['frames']]
    for c in range(n):
        a=cyc[c]; t=cyc[n+c]
        for s in range(len(a)):
            nxt=a[(s+1)%len(a)]; m=t[s] if s<len(t) else 65535
            yield c,s,len(a),a[s],nxt,m,area[a[s]],area[nxt],(None if m==65535 else area[m])
def stat(ref):
    r=load(ref)
    if r is None: return ref,None
    out=collections.Counter()
    for c,s,n,i,j,m,L,R,M in slots(r):
        out['slots']+=1
        if M is None:
            out['natif']+=1
            if i!=j and s<n-1 and min(L,R)>8: out['natif_mvt']+=1
            continue
        lo=min(L,R)
        if lo<=8: continue
        out['inter']+=1; q=M/lo
        for k in (10,25,50,75): out[f'<{k}%']+= q<k/100
    return ref,dict(out)
if __name__=='__main__':
    refs=sys.argv[1:]
    with ProcessPoolExecutor(8) as e:
        for ref,o in e.map(stat,refs): print(f'{ref:9}',o)
