import sys,json,zlib,lzma,numpy as np,collections,random,struct,os
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts')
import palette_registry as pr
R='G:/AI/BG2_Upscale/'
d=json.load(open(R+'releases/BG2-HD-Upscale/manifests/content.json'))['entries']
s=[x for x in d if x['kind']=='sprite' and x['destination'].endswith('.registry')]
s.sort(key=lambda x:x['bytes'])
for pick in [s[len(s)//2], s[int(len(s)*0.9)]]:
    r=pr.inspect(R+pick['source'],include_frames=True)
    fr=[f for x in r['frame_data'] for f in x['frames']]
    I=b''.join(f['I'] for f in fr); F=b''.join(f['F'] for f in fr)
    hdr=len(fr)*568
    print(pick['bytes'],'frames',len(fr),'hdrs',hdr,'XPRESS I',r['stored_index_bytes'],'F',r['stored_fraction_bytes'])
    zi=sum(len(zlib.compress(f['I'],9)) for f in fr); zf=sum(len(zlib.compress(f['F'],9)) for f in fr if f['F'])
    li=len(lzma.compress(I,preset=9|lzma.PRESET_EXTREME)); lf=len(lzma.compress(F,preset=9|lzma.PRESET_EXTREME)) if F else 0
    print('   per-frame zlib9: I',zi,'F',zf,'| whole-file lzma: I',li,'F',lf)
    hb=b''.join(bytes(f['representatives'].tobytes())+bytes(f['dep']) for f in fr)
    print('   headers lzma:',len(lzma.compress(hb,preset=9)),'of',len(hb))
# PVRZ
p=[x for x in d if x['destination'].lower().endswith('.pvrz') and x['kind']=='map']
random.seed(1); smp=random.sample(p,25)
tot=comp=z9=xz=0;fmts=collections.Counter()
for x in smp:
    b=open(R+x['source'],'rb').read()
    raw=zlib.decompress(b[4:]) if False else None
    try:
        raw=zlib.decompress(b[4:]); hdr=4
    except Exception:
        raw=zlib.decompress(b)
    pf=struct.unpack_from('<Q',raw,8)[0]; fmts[pf]+=1
    tot+=len(raw); comp+=len(b); z9+=len(zlib.compress(raw,9))+4
    xz+=len(lzma.compress(raw,preset=6))
print('PVRZ sample raw',tot,'orig',comp,'zlib9',z9,'lzma',xz,'fmts',fmts)
