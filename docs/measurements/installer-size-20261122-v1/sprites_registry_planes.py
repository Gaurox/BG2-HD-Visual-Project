import sys,json,zlib,lzma,numpy as np,collections
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts')
import palette_registry as pr
d=json.load(open('G:/AI/BG2_Upscale/releases/BG2-HD-Upscale/manifests/content.json'))['entries']
s=[x for x in d if x['kind']=='sprite' and x['destination'].endswith('.registry')]
s.sort(key=lambda x:x['bytes'])
tot=collections.Counter()
for pick in [s[len(s)//2], s[int(len(s)*0.9)], s[-5]]:
    p='G:/AI/BG2_Upscale/'+pick['source']
    r=pr.inspect(p,include_frames=True)
    I=F=0; n=len(r['frame_data'])
    fr=sum(len(x['frames']) for x in r['frame_data'])
    stored_i=r['stored_index_bytes']; stored_f=r['stored_fraction_bytes']
    hdr=fr*568
    print(pick['bytes'],'frames',fr,'hdr',hdr,'storedI',stored_i,'storedF',stored_f,'logicalI',r['index_bytes'],'logicalF',r['fraction_bytes'],'frac_frames',r['fractional_frame_count'])
    # test alt codecs on I planes
    sample=[f for x in r['frame_data'] for f in x['frames']][:400]
    li=sum(len(f['I']) for f in sample); 
    z=sum(len(zlib.compress(f['I'],9)) for f in sample)
    x=sum(len(lzma.compress(f['I'],preset=6)) for f in sample)
    # 2x2 uniformity
    uni=0;tt=0
    for f in sample:
        w,h=f['geometry'][:2]; a=np.frombuffer(f['I'],np.uint8).reshape(h*2,w*2)
        b=a[0::2,0::2];c=a[1::2,1::2];e=a[0::2,1::2];g=a[1::2,0::2]
        uni+=np.sum((b==c)&(b==e)&(b==g)); tt+=b.size
    # compress native-res (top-left) only
    nat=sum(len(zlib.compress(np.ascontiguousarray(np.frombuffer(f['I'],np.uint8).reshape(f['geometry'][1]*2,f['geometry'][0]*2)[0::2,0::2]).tobytes(),9)) for f in sample)
    print('  sample I logical',li,'zlib9',z,'lzma',x,'2x2uniform %.3f'%(uni/tt),'native-res zlib9',nat)
    # Fractional plane F
    fs=[f for f in sample if f['F']]
    if fs:
        print('  F planes in sample',len(fs),'F logical',sum(len(f['F']) for f in fs),'zlib9',sum(len(zlib.compress(f['F'],9)) for f in fs))
