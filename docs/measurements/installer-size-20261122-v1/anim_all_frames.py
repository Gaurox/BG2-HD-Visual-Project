"""LECTURE SEULE. Tolerance x2/x3 de TOUTES les frames physiques du pack animations de zones (7622), SSIM/PSNR sur RGBA premultiplie.
Simulation = reduction BOX puis agrandissement bilineaire (equivalent GPU LINEAR, echantillonneur des textures d'animation de zone).
Sortie : anim_all_frames.json (par sha) + anim_all_resources.json (par ressource). Usage : python anim_all_frames.py [--workers N]"""
import json,sys,time,zipfile,collections
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim
ROOT=Path('G:/AI/BG2_Upscale'); PACK=ROOT/'pipeline/recipes/area-animation-tiles-20261121-v1/run/area-animations-tiled-test.zip'
OUT=ROOT/'docs/measurements/installer-size-20261122-v1'
GAME=Path("G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition/iee-assets/areas")
# Le pack tuile stocke des frames rognees ; les frames COMPLETES (octets identiques aux SHA du manifeste) sont les fichiers loose du jeu (lecture seule).
def premul(a):
    a=a.astype(np.float32); return np.concatenate([a[...,:3]*a[...,3:4]/255,a[...,3:4]],-1)
def sim(p,fac):
    h,w=p.shape[:2]; lw,lh=max(1,round(w*fac/4)),max(1,round(h*fac/4))
    d=[Image.fromarray(p[...,c],'F').resize((lw,lh),Image.BOX) for c in range(4)]
    return np.clip(np.stack([np.asarray(c.resize((w,h),Image.BILINEAR)) for c in d],-1),0,255)
def work(job):
    sha,w,h,path=job
    b=Path(path).read_bytes()
    if len(b)!=w*h*4: return sha,{'err':'size'}
    a=np.frombuffer(b,np.uint8).reshape(h,w,4); al=a[...,3]
    r={'w':w,'h':h,'bytes':len(b),'a0':float((al==0).mean()),'apart':float(((al>0)&(al<255)).mean()),'rgb_under_a0':float(((a[...,:3]!=0).any(-1)&(al==0)).mean())}
    if al.max()==0: r['empty']=True; return sha,r
    p=premul(a)
    for k,fac in (('x2',2),('x3',3)):
        u=sim(p,fac); mse=float(((p-u)**2).mean())
        r['ssim_'+k]=float(ssim(p,u,channel_axis=-1,data_range=255.0,win_size=min(7,(min(h,w)|1) if min(h,w)<7 else 7))) if min(h,w)>=7 else 1.0
        r['psnr_'+k]=float(10*np.log10(255**2/mse)) if mse>0 else 99.0
    return sha,r
if __name__=='__main__':
    workers=int(sys.argv[sys.argv.index('--workers')+1]) if '--workers' in sys.argv else 12
    z=zipfile.ZipFile(PACK); frames={}; res=[]
    for m in [i.filename for i in z.infolist() if i.filename.endswith('/manifest.json')]:
        j=json.loads(z.read(m))
        for r in j['resources']:
            res.append({'area':j['area_id'],'resref':r['resref'],'frames':[f['sha256'] for f in r['frames']]})
            for f in r['frames']: frames.setdefault(f['sha256'],(*f['physical_size_x4'],str(GAME/j['area_id']/f['asset'])))
    jobs=[(s,w,h,pth) for s,(w,h,pth) in frames.items()]; print('frames',len(jobs),'resources',len(res),flush=True)
    out={}; t0=time.time()
    with Pool(workers) as P:
        for i,(s,r) in enumerate(P.imap_unordered(work,jobs,chunksize=8),1):
            out[s]=r
            if i%500==0: print(i,len(jobs),f'{time.time()-t0:.0f}s',flush=True)
    json.dump(out,open(OUT/'anim_all_frames.json','w'))
    json.dump(res,open(OUT/'anim_all_resources.json','w'))
    print('done',len(out),f'{time.time()-t0:.0f}s')
