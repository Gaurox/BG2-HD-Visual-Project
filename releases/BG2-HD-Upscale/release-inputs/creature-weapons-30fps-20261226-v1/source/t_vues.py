"""residu du modele 3D par groupe de 9 vues (repos, marche...), et tenues"""
import pickle,numpy as np,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import lame3d
H=Path(__file__).resolve().parent/'gestes'; M=lame3d.proj(1,np.radians(40))
def job(p):
    T=pickle.load(open(p,'rb')); ho,lo=pickle.load(open(p.with_suffix('.meta'),'rb')); o=[]
    for g in range(len(T)//9):
        S=T[9*g:9*g+9]; n=max(map(len,S)); R=[];sg=0;k=0
        for s in range(n):
            b=lame3d.fit(S,s,M)
            if b: R+=list(b[2]); sg+=(b[3]<0).sum(); k+=len(b[3])
        o.append((g,sorted({len(x) for x in S}),round(float(np.median(R)),3) if R else None,round(float(np.percentile(R,90)),3) if R else None,f'{sg/max(k,1):.0%}','boucle' if 9*g in lo else ''))
    return p.stem,len(ho),len(lo),o
if __name__=='__main__':
    with ProcessPoolExecutor(8) as e:
        for r in e.map(job,[H/f'{z}{a}.pkl' for z in 'MS' for a in('1G1','1OG1','2G1')]): print(*r[:3]); [print('   ',x) for x in r[3]] if r[0][0]=='M' else print('   ',[x[2] for x in r[3]])
