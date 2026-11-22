import zlib,lzma,os,struct,time,sys,random
R='G:/AI/BG2_Upscale/'
def ratio(b):
    t=time.time(); z=len(zlib.compress(b,6)); t1=time.time()-t
    t=time.time(); x=len(lzma.compress(b,preset=3)); t2=time.time()-t
    return f'zlib6 {100*z/len(b):5.1f}% ({t1:.1f}s)  lzma3 {100*x/len(b):5.1f}% ({t2:.1f}s)'
def delta_rgba(b):
    import numpy as np
    a=np.frombuffer(b,dtype=np.uint8)
    n=len(a)//4*4
    a=a[:n].reshape(-1,4).astype(np.int16)
    d=(a[1:]-a[:-1])&255
    return d.astype(np.uint8).tobytes()
def planar(b):
    import numpy as np
    a=np.frombuffer(b,dtype=np.uint8)
    n=len(a)//4*4
    return a[:n].reshape(-1,4).T.tobytes()
bin_='effects/research/rgba-tile-sharing-20261121-v1/pack-release/EffectSharedTiles-X4.bin'
sz=os.path.getsize(R+bin_); print('bin',sz)
with open(R+bin_,'rb') as f:
    for off in [0.1,0.5,0.9]:
        f.seek(int(sz*off)//4*4); b=f.read(48<<20)
        print('effects bin @',off,ratio(b),'| delta',ratio(delta_rgba(b)),'| planar',ratio(planar(b)))
