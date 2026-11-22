import sys,struct,zlib,numpy as np
sys.path.insert(0,'G:/AI/BG2_Upscale/docs/measurements/installer-size-20261122-v1')
from rdo_lite import dec_color,dec_alpha
G="G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition/iee-qa-backups/optim-test-ar3000-full-20261122-v1/pages/"
def run(path,T,offs):
    b=open(path,'rb').read(); raw=zlib.decompress(b[4:])
    pf=struct.unpack_from('<Q',raw,8)[0]; h,w=struct.unpack_from('<II',raw,24); meta=struct.unpack_from('<I',raw,48)[0]
    off=52+meta; body=raw[off:]; bs=8 if pf==7 else 16; nb=len(body)//bs
    blk=np.frombuffer(body[:nb*bs],np.uint8).reshape(nb,bs).copy()
    dec=lambda x: dec_color(x[:,bs-8:]) if bs==8 else np.concatenate([dec_color(x[:,8:]),dec_alpha(x[:,:8])],2)
    D=dec(blk); cur=blk.copy(); curD=D.copy(); wb=w//4
    offsets={'4':(1,wb,2,wb+1),'10':(1,wb,2,wb+1,3,4,wb-1,2*wb,wb+2,wb*3)}[offs]
    for o in offsets:
        idx=np.arange(o,nb); cand=cur[idx-o]; candD=curD[idx-o]
        e=((candD-D[idx])**2).mean((1,2))   # error vs ORIGINAL block (no drift accumulation)
        ok=(e<=T)&(~(cur[idx]==cand).all(1)); sel=idx[ok]; cur[sel]=cand[ok]; curD[sel]=candD[ok]
    mse=((curD-D)**2).mean(); ps=10*np.log10(255**2/mse) if mse>0 else 99
    new=raw[:off]+cur.tobytes()+body[nb*bs:]
    return len(b),len(zlib.compress(new,9))+4,ps
pages=[f'A3000{i:02d}.PVRZ' for i in (0,5,12,20,30,38)]
print('T offs  size%  PSNR(min..mean)')
for offs in ('4','10'):
  for T in (16,32,64,128,256):
    r=[run(G+p,T,offs) for p in pages]; s0=sum(x[0] for x in r); s1=sum(x[1] for x in r)
    print(f'{T:3d} {offs:>3s}  {100*s1/s0:5.1f}%  {min(x[2] for x in r):.1f}..{sum(x[2] for x in r)/len(r):.1f} dB')
