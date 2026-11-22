import json,zlib,struct,sys,numpy as np,collections,os
from multiprocessing import Pool
R='G:/AI/BG2_Upscale/'
def opaque_blocks_bc3(body):
    a=np.frombuffer(body,np.uint8).reshape(-1,16)
    a0,a1=a[:,0],a[:,1]
    bits=np.zeros(len(a),np.uint64)
    for k in range(6): bits|=a[:,2+k].astype(np.uint64)<<np.uint64(8*k)
    idx=np.stack([(bits>>np.uint64(3*i))&np.uint64(7) for i in range(16)],1)
    # opaque if all decoded alpha ==255
    flat=(a0==255)&(a1==255)&((idx!=6).all(1))
    flat|=(a0==255)&(a1<255)&((idx==0).all(1))   # a0>a1: idx0 -> a0=255 only
    return flat
def f(x):
    p,k=x
    if isinstance(p,tuple):
        import zipfile
        b=zipfile.ZipFile(R+p[0]).read(p[1]); p=p[0]+'::'+p[1]
    else:
        b=open(R+p,'rb').read()
    try: raw=zlib.decompress(b[4:])
    except Exception: raw=zlib.decompress(b)
    pf=struct.unpack_from('<Q',raw,8)[0]; w,h=struct.unpack_from('<II',raw,28)[::-1][::-1] if False else struct.unpack_from('<II',raw,24)
    meta=struct.unpack_from('<I',raw,48)[0]
    body=raw[52+meta:]
    r=dict(p=p,k=k,fmt=pf,comp=len(b),raw=len(raw),w=w,h=h)
    if pf==11:
        o=opaque_blocks_bc3(body[:len(body)//16*16]); r['blocks']=len(o); r['opaque']=int(o.sum()); r['allopaque']=bool(o.all())
    return r
if __name__=='__main__':
    d=json.load(open(R+'releases/BG2-HD-Upscale/manifests/content.json'))['entries']
    seen=set(); L=[]; zips={}
    import zipfile
    for x in d:
        if x['destination'].lower().endswith('.pvrz') and x['sha256'] not in seen:
            seen.add(x['sha256'])
            with open(R+x['source'],'rb') as fh: magic=fh.read(2)
            if magic==b'PK':
                if x['source'] not in zips:
                    zips[x['source']]=[i.filename for i in zipfile.ZipFile(R+x['source']).infolist() if i.filename.lower().endswith('.pvrz')]
                continue
            L.append((x['source'],x['kind']))
    for s,names in zips.items():
        for n in names: L.append(((s,n),'map'))
    print('zips',len(zips),{s:len(v) for s,v in zips.items()},flush=True)
    print(len(L),flush=True)
    with Pool(8) as P: res=P.map(f,L,chunksize=8)
    json.dump(res,open(sys.argv[1],'w'))
    c=collections.defaultdict(lambda:[0,0,0,0])
    for r in res:
        k=(r['k'],r['fmt']); c[k][0]+=1; c[k][1]+=r['comp']; c[k][2]+=r['raw']
        if r['fmt']==11 and r['allopaque']: c[k][3]+=r['comp']
    for k,v in c.items(): print(k,'pages',v[0],'comp GB %.2f'%(v[1]/2**30),'raw GB %.2f'%(v[2]/2**30),'allopaque comp GB %.2f'%(v[3]/2**30))
