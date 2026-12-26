import natif,lames,collections
from concurrent.futures import ProcessPoolExecutor
def job(ref):
    r=lames.load(ref); nat,ho,lo=natif.cycles(ref,r); follow=[]
    for c,s in ho: n=len(nat[c]); follow.append((nat[c][s]==nat[c][s-1],nat[c][(s+1)%n]!=nat[c][s],s==0))
    return ref,ho,lo,collections.Counter(follow)
if __name__=='__main__':
    with ProcessPoolExecutor(8) as e: R=list(e.map(job,[f'WQM{w}G1' for w in('S0','S3','SC','SS','DD','AX','MC','CL','WH','FL','FS','F2','GS','HB','S2','SP','QS','BW','BS','CB','SL')]))
    U=collections.Counter(h for _,h,_,_ in R for h in h)
    for ref,h,l,f in R: print(ref,len(h),'boucles',sorted({c//9 for c in l}),dict(f),'seuls ici',sum(U[x]==1 for x in h))
    print('par nb d armes',sorted(collections.Counter(U.values()).items()))
