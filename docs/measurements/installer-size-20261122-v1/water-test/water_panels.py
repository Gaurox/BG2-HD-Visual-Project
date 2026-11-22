"""Simulate x2/x3 storage (down BOX -> up bilinear, premultiplied) on water animation frames and build comparison panels."""
import zipfile,json,sys,numpy as np
from PIL import Image
Z=zipfile.ZipFile('G:/AI/BG2_Upscale/pipeline/recipes/area-animation-tiles-20261121-v1/run/area-animations-tiled-test.zip')
OUT=sys.argv[1]
def frame(area,resref,idx):
    j=json.loads(Z.read(f'iee-assets/areas/{area}/manifest.json'))
    r=next(r for r in j['resources'] if r['resref']==resref); f=r['frames'][idx]
    w,h=f['physical_size_x4']; a=np.frombuffer(Z.read(f'frames/{f["sha256"]}.rgba'),np.uint8).reshape(h,w,4)
    return a
def premul(a):
    a=a.astype(np.float32); return np.concatenate([a[...,:3]*a[...,3:4]/255,a[...,3:4]],-1)
def sim(p,fac):
    h,w=p.shape[:2]; lw,lh=round(w*fac/4),round(h*fac/4)
    down=[Image.fromarray(p[...,c],'F').resize((lw,lh),Image.BOX) for c in range(4)]
    return np.clip(np.stack([np.asarray(c.resize((w,h),Image.BILINEAR)) for c in down],-1),0,255)
def comp(p,bg):
    return np.clip(p[...,:3]+np.array(bg,np.float32)*(1-p[...,3:4]/255),0,255).astype(np.uint8)
for area,res,idx in (('AR3000','AM3000A',10),('AR0700','AM0700A',5)):
    p=premul(frame(area,res,idx)); h,w=p.shape[:2]
    v={'x4 original':p,'x3 stocke':sim(p,3),'x2 stocke':sim(p,2)}
    # crop: window with most alpha-weighted gradient energy
    g=np.abs(np.diff(p[...,:3].mean(-1),axis=0))[:, :-1]+np.abs(np.diff(p[...,:3].mean(-1),axis=1))[:-1]
    cs=240; best=(0,0,0)
    for y in range(0,h-cs,40):
        for x in range(0,w-cs,40):
            e=g[y:y+cs,x:x+cs].sum()*(p[y:y+cs,x:x+cs,3].mean()/255)
            if e>best[0]: best=(e,y,x)
    _,y0,x0=best
    rows=[]
    for bg in ((90,90,90),):
        panels=[]
        for k,a in v.items():
            c=comp(a,bg)[y0:y0+cs,x0:x0+cs]; panels.append(np.kron(c,np.ones((3,3,1),np.uint8)))
        d=np.abs(comp(v['x4 original'],bg).astype(np.int16)-comp(v['x2 stocke'],bg).astype(np.int16))[y0:y0+cs,x0:x0+cs]
        panels.append(np.kron(np.clip(d*8,0,255).astype(np.uint8),np.ones((3,3,1),np.uint8)))
        rows.append(np.concatenate(panels,1))
    Image.fromarray(np.concatenate(rows,0)).save(f'{OUT}/{area}-{res}-f{idx}-crop{cs}-orig_x3_x2_diffx8.png')
    print(area,res,'crop',y0,x0,'full',w,h)
