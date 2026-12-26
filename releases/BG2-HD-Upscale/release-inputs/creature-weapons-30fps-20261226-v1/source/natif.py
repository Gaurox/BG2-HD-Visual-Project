"""BAM d'origine : images, cycles natifs, tenues et boucles des feuilles actuelles"""
import struct,zlib,numpy as np,bg2lib
from pathlib import Path
_s=(Path(__file__).resolve().parent.parent/'furie-celeste-attaques-20261226-v1/build.py').read_text(encoding='utf-8'); _n={'struct':struct,'np':np}; exec(_s[_s.index('def decode('):_s.index('report={}')],_n); decode,encode=_n['decode'],_n['encode']; _k=None
def rawbam(ref):
    global _k
    if _k is None: b,res=bg2lib.load_key(); _k=(b,{n.upper():x for n,t,x in res if t==0x3e8})
    d=bg2lib.resolve_resource(_k[0],_k[1][ref])[0]; return zlib.decompress(d[12:]) if d[:4]==b'BAMC' else d
def cycles(ref,r,dec=None):
    """nat, tenues {(c,s)}, boucles {c}"""
    nc=r['cycles'][-1][2]; _,cyc,lk,_,_=dec or decode(rawbam(ref)); nat=[list(lk[s:s+n]) for n,s in cyc][:nc]; full,tw=r['cycles'][:nc],r['cycles'][nc:2*nc]
    hold={(c,s) for c in range(nc) for s,(a,b) in enumerate(zip(nat[c],full[c])) if a!=b}; loop={c for c in range(nc) if nat[c] and ((len(tw[c])==len(nat[c]) and tw[c][-1]!=65535) or (c,len(nat[c])-1) in hold)}
    return nat,hold,loop
def tenues(nat,loop):
    """2e temps de chaque pose tenue exactement deux temps, suivie d'une autre pose"""
    out=set()
    for c,cy in enumerate(nat):
        s=0; n=len(cy)
        while s<n:
            e=s
            while e+1<n and cy[e+1]==cy[s]: e+=1
            if e-s==1 and (e+1<n and cy[e+1]!=cy[s] or e==n-1 and c in loop and cy[0]!=cy[s]): out.add((c,e))
            s=e+1
    return out
