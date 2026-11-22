import json,numpy as np,random,sys,collections,os
from PIL import Image
from skimage.metrics import structural_similarity as ssim, peak_signal_noise_ratio as psnr
R='G:/AI/BG2_Upscale/'
m=json.load(open(R+'releases/BG2-HD-Upscale/release-inputs/effects/accepted-crop-20261121-v1/manifest.json'))
by=collections.defaultdict(list)
for f in m['frames']: by[f['resref']].append(f)
random.seed(11)
def premul(a):
    a=a.astype(np.float32); al=a[...,3:4]/255
    return np.concatenate([a[...,:3]*al,a[...,3:4]],-1)
def test(arr):
    h,w=arr.shape[:2]; p=premul(arr); out={}
    for name,fac in (('x2',2),('x3',3)):
        lw,lh=max(1,round(w*fac/4)),max(1,round(h*fac/4))
        down=[Image.fromarray(p[...,c],'F').resize((lw,lh),Image.BOX) for c in range(4)]
        up=np.clip(np.stack([np.asarray(c.resize((w,h),Image.BILINEAR)) for c in down],-1),0,255)
        s=ssim(p,up,channel_axis=-1,data_range=255.0,win_size=min(7,min(h,w)|1)) if min(h,w)>=7 else 1.0
        out[name]=(float(s),float(psnr(p,up,data_range=255.0)))
    return out
rows=[]
for ref,fr in by.items():
    pick=random.sample(fr,min(2,len(fr)))
    res={'x2':[],'x3':[]}
    for f in pick:
        p=R+f['source']
        if not os.path.exists(p): continue
        w,h=f['physical_size_x4']; b=open(p,'rb').read()
        if len(b)!=w*h*4: continue
        a=np.frombuffer(b,np.uint8).reshape(h,w,4)
        if a[...,3].max()==0: continue
        o=test(a)
        for k in res: res[k].append(o[k])
    if res['x2']:
        rows.append(dict(resref=ref,frames=len(fr),bytes=sum(f['bytes'] for f in fr),w=fr[0]['physical_size_x4'][0],h=fr[0]['physical_size_x4'][1],
          ssim_x2=min(x[0] for x in res['x2']),psnr_x2=min(x[1] for x in res['x2']),ssim_x3=min(x[0] for x in res['x3']),psnr_x3=min(x[1] for x in res['x3'])))
json.dump(rows,open(sys.argv[1],'w'))
tot=sum(r['bytes'] for r in rows); print(len(rows),'resources',tot/2**30,'GB dense')
for th in (0.995,0.99,0.98,0.95):
    for k in ('x2','x3'):
        sel=[r for r in rows if r['ssim_'+k]>=th]; b=sum(r['bytes'] for r in sel)
        print(f'ssim>={th} {k}: {b/2**30:.2f} GB ({100*b/tot:.0f}%) n={len(sel)}/{len(rows)}')
