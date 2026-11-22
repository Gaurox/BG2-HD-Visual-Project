import json,collections,sys
F=json.load(open('anim_all_frames.json')); R=json.load(open('anim_all_resources.json'))
err=[s for s,v in F.items() if 'err' in v]; empty=[s for s,v in F.items() if v.get('empty')]
print('frames',len(F),'err',len(err),'empty',len(empty))
F={s:v for s,v in F.items() if 'err' not in v}
GB=2**30; tot=sum(v['bytes'] for v in F.values()); print('total GB %.2f'%(tot/GB))
def rm(r,k):
    xs=[F[s]['ssim_'+k] for s in r['frames'] if s in F and 'ssim_'+k in F[s]]; return min(xs) if xs else 1.0
def decide(th2,th3):
    pf={}
    for r in R:
        m2,m3=rm(r,'x2'),rm(r,'x3'); sc=2 if m2>=th2 else 3 if m3>=th3 else 4
        for s in r['frames']:
            if s in F: pf[s]=max(pf.get(s,0),sc)
    return sum(F[s]['bytes']*(sc/4)**2 for s,sc in pf.items()),collections.Counter(pf.values()),pf
for th2,th3 in ((0.995,0.997),(0.99,0.995),(0.985,0.99),(0.98,0.99),(0.97,0.985),(0.95,0.98)):
    b,c,_=decide(th2,th3); print(f'x2>={th2} / x3>={th3}: {b/GB:.2f} GB ({100*b/tot:.0f}%) -{(tot-b)/GB:.2f} GB  frames by scale {dict(c)}')
W=lambda k:sum(v[k]*v['w']*v['h'] for v in F.values())/sum(v['w']*v['h'] for v in F.values())
print('pixels alpha==0 %.1f%%  RGB!=0 under alpha0 %.1f%%  partial alpha %.1f%%'%(100*W('a0'),100*W('rgb_under_a0'),100*W('apart')))
