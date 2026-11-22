import zipfile,zlib,lzma,io,numpy as np,random,json
from PIL import Image
R='G:/AI/BG2_Upscale/'
z=zipfile.ZipFile(R+'pipeline/recipes/area-animation-tiles-20261121-v1/run/area-animations-tiled-test.zip')
rg=[i for i in z.infolist() if i.filename.endswith('.rgba')]
random.seed(3); smp=random.sample(rg,30)
raw=zl=xz=wp=0; webp_n=0
for i in smp:
    b=z.read(i)
    raw+=len(b); zl+=len(zlib.compress(b,6)); 
    a=np.frombuffer(b,np.uint8); 
    xz+=len(lzma.compress(b,preset=3))
    # try webp lossless if square-ish dims: guess width from size
    n=len(b)//4
    # guess common widths
    for w in (1024,512,2048,768,640,1280,960,800,1600,400,1000):
        if n%w==0 and 16<=n//w<=4096:
            im=Image.frombuffer('RGBA',(w,n//w),b,'raw','RGBA',0,1)
            bio=io.BytesIO(); im.save(bio,'WEBP',lossless=True,quality=60,method=4,exact=True); wp+=len(bio.getvalue()); webp_n+=len(b); break
print('raw',raw,'zlib6',zl/raw,'lzma3',xz/raw,'webp-ll (on',webp_n/raw,'of sample)',wp/max(webp_n,1))
# alpha content: fraction of pixels alpha==0 and RGB nonzero under alpha 0
tot=0;a0=0;rgbunder=0
for i in smp[:10]:
    a=np.frombuffer(z.read(i),np.uint8).reshape(-1,4)
    m=a[:,3]==0; tot+=len(a); a0+=m.sum(); rgbunder+=(a[m,:3]!=0).any(1).sum()
print('alpha0 frac',a0/tot,'nonzero RGB under alpha0 frac of those',rgbunder/max(a0,1))
