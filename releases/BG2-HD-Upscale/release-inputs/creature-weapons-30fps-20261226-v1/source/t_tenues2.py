import natif,lames,collections,sys
from concurrent.futures import ProcessPoolExecutor
def job(ref):
    r=lames.load(ref); nat,ho,lo=natif.cycles(ref,r); T=natif.tenues(nat,lo); sig=[tuple(a==b for a,b in zip(x,x[1:])) for x in nat]; return ref,len(ho),len(T),len(ho-T),len(T-ho),sig,[tuple(x) for x in nat],sorted({c//9 for c in lo})
if __name__=='__main__':
    W=['S3','S0','S1','SC','SS','DD','AX','MC','MS','M2','CL','WH','FL','F0','F1','F2','F3','FS','GS','HB','S2','SP','QS','Q2','Q3','Q4','BW','BS','CB','SL']; J=[f'WQ{z}{w}{a}' for z in 'SMNL' for w in W for a in('G1','OG1') if a=='G1' or W.index(w)<18]
    with ProcessPoolExecutor(12) as e: R=list(e.map(job,J))
    for z in 'SMNL':
        q=[r for r in R if r[0][2]==z]; S=q[0][5]; X=q[0][6]
        for r in q:
            d=[c for c in range(len(S)) if r[5][c]!=S[c]]; m=[c for c in range(len(S)) if r[6][c]!=X[c]]
            if d or r[3] or m or r[4]>25 or r[7] not in([0,2],[]): print(r[0],'tenues actuelles',r[1],'regle',r[2],'hors regle',r[3],'manquantes',r[4],'| rythme different',len(d),sorted({c//9 for c in d}),'| index differents',len(m),'boucles',r[7])
