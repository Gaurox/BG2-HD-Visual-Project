"""Verifie run/pages : sources, en-tetes PVR, tailles decompressees, et bilan de taille. Lecture seule."""
import hashlib,json,struct,sys,zlib
from multiprocessing import Pool
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[2]; RUN=HERE/'run'
CONTENT=ROOT/'releases/BG2-HD-Upscale/manifests/content.json'
RESTORED=ROOT/'pipeline/recipes/map-original-sharing-20261121-v1/run/restored/override'
def chk(job):
    k,kind,src=job
    s=((ROOT/src) if kind=='file' else (RESTORED/src)).read_bytes(); o=(RUN/'pages'/f'{k}.PVRZ').read_bytes()
    if hashlib.sha256(s).hexdigest().upper()!=k: return k,'source-sha',len(s),len(o)
    try: rs=zlib.decompress(s[4:]); ro=zlib.decompress(o[4:])
    except Exception as e: return k,'zlib:'+str(e)[:30],len(s),len(o)
    if struct.unpack_from('<I',o,0)[0]!=len(ro) or len(ro)!=len(rs): return k,'raw-length',len(s),len(o)
    meta=struct.unpack_from('<I',rs,48)[0]; off=52+meta
    if rs[:off]!=ro[:off]: return k,'header',len(s),len(o)
    return k,'ok' if len(o)<len(s) else 'unchanged',len(s),len(o)
if __name__=='__main__':
    ents=json.loads(CONTENT.read_bytes())['entries']; jobs={}; names={}
    for x in ents:
        if x['kind']!='map' or not x['destination'].lower().endswith('.pvrz'): continue
        k=x['sha256'].upper(); names.setdefault(k,[]).append(x['destination'])
        if k not in jobs: jobs[k]=(k,'restored' if x['source'].lower().endswith('.zip') else 'file',Path(x['destination']).name if x['source'].lower().endswith('.zip') else x['source'])
    missing=[k for k in jobs if not (RUN/'pages'/f'{k}.PVRZ').exists()]; print('unique',len(jobs),'missing',len(missing))
    with Pool(12) as P: res=P.map(chk,[j for k,j in jobs.items() if k not in missing],chunksize=8)
    import collections
    st=collections.Counter(r[1] for r in res); print(dict(st))
    ub=sum(r[2] for r in res); ua=sum(r[3] for r in res)
    ib=sum(r[2]*len(names[r[0]]) for r in res); ia=sum(r[3]*len(names[r[0]]) for r in res)
    print(f'unique pages  : {ub/2**30:.3f} -> {ua/2**30:.3f} GiB ({100*ua/ub:.1f}%)')
    print(f'installed (all destinations): {ib/2**30:.3f} -> {ia/2**30:.3f} GiB ({100*ia/ib:.1f}%)')
    json.dump({'status':dict(st),'unique':[ub,ua],'installed':[ib,ia],'bad':[r for r in res if r[1] not in ('ok','unchanged')]},open(RUN/'verify.json','w'),indent=1)
