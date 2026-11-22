import zipfile,json,numpy as np,random,sys
from PIL import Image
from skimage.metrics import structural_similarity as ssim, peak_signal_noise_ratio as psnr
Z=zipfile.ZipFile('G:/AI/BG2_Upscale/pipeline/recipes/area-animation-tiles-20261121-v1/run/area-animations-tiled-test.zip')
random.seed(7)
rows=[]
def premul(a):
    a=a.astype(np.float32); al=a[...,3:4]/255
    return np.concatenate([a[...,:3]*al,a[...,3:4]],-1)
def test(arr,f):
    h,w=arr.shape[:2]
    im=Image.fromarray(arr,'RGBA')
    # premultiplied resampling (what GPU linear on premult would do); use premult arrays for both
    p=premul(arr)
    out={}
    for name,fac in (('x2',2),('x3',3)):
        lw,lh=max(1,round(w*fac/4)),max(1,round(h*fac/4))
        chans=[Image.fromarray(p[...,c],'F') for c in range(4)]
        down=[c.resize((lw,lh),Image.BOX) for c in chans]
        up=np.stack([np.asarray(c.resize((w,h),Image.BILINEAR)) for c in down],-1)
        up=np.clip(up,0,255)
        dr=255.0
        s=ssim(p,up,channel_axis=-1,data_range=dr) if min(h,w)>=7 else 1.0
        out[name]=(float(s),float(psnr(p,up,data_range=dr)))
    return out
for n in [i.filename for i in Z.infolist() if i.filename.endswith('/manifest.json')]:
    j=json.loads(Z.read(n))
    for r in j['resources']:
        fr=r['frames']; pick=random.sample(fr,min(3,len(fr)))
        res={'x2':[],'x3':[]}
        for f in pick:
            w,h=f['physical_size_x4']
            try: b=Z.read(f'frames/{f["sha256"]}.rgba')
            except KeyError: continue
            if len(b)!=w*h*4: continue
            a=np.frombuffer(b,np.uint8).reshape(h,w,4)
            if a[...,3].max()==0: continue
            o=test(a,f)
            for k in res: res[k].append(o[k])
        if res['x2']:
            tot=sum(f['bytes'] for f in fr)
            rows.append(dict(area=j['area_id'],resref=r['resref'],frames=len(fr),bytes=tot,w=fr[0]['physical_size_x4'][0],h=fr[0]['physical_size_x4'][1],
                ssim_x2=min(x[0] for x in res['x2']),psnr_x2=min(x[1] for x in res['x2']),ssim_x3=min(x[0] for x in res['x3']),psnr_x3=min(x[1] for x in res['x3'])))
json.dump(rows,open(sys.argv[1],'w'))
print(len(rows))
tot=sum(r['bytes'] for r in rows)
for th in (0.995,0.99,0.98,0.95):
    for k in ('x2','x3'):
        b=sum(r['bytes'] for r in rows if r['ssim_'+k]>=th)
        print(f'ssim>={th} {k}: {b/2**30:.2f} GB of {tot/2**30:.2f} ({100*b/tot:.0f}%)  n={sum(1 for r in rows if r["ssim_"+k]>=th)}/{len(rows)}')
