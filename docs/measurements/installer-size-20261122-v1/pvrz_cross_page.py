import json,zlib,lzma,collections,struct,random
R='G:/AI/BG2_Upscale/'
d=json.load(open(R+'releases/BG2-HD-Upscale/manifests/content.json'))['entries']
m=[x for x in d if x['kind']=='map' and x['destination'].lower().endswith('.pvrz')]
by=collections.defaultdict(list)
for x in m: by[x['payload_group']].append(x)
print(len(by),'map groups; sizes MB top:',sorted((round(sum(y['bytes'] for y in v)/2**20),k) for k,v in by.items())[-5:])
random.seed(5)
keys=random.sample([k for k,v in by.items() if 8<=len(v)<=40],4)
for k in keys:
    pages=[]; 
    for x in by[k]:
        b=open(R+x['source'],'rb').read()
        try: raw=zlib.decompress(b[4:])
        except Exception: raw=zlib.decompress(b)
        pages.append((x['destination'].split('/')[-1],raw,len(b)))
    orig=sum(p[2] for p in pages)
    indiv=sum(len(lzma.compress(p[1],preset=6)) for p in pages)
    cat=b''.join(p[1] for p in pages)
    big=len(lzma.compress(cat,format=lzma.FORMAT_RAW,filters=[{'id':lzma.FILTER_LZMA2,'preset':6,'dict_size':256<<20}]))
    # block dup rate
    bs=collections.Counter(); tot=0
    for n,raw,_ in pages:
        pf=struct.unpack_from('<Q',raw,8)[0]; bsz=8 if pf==7 else 16
        body=raw[52:]
        for o in range(0,len(body)-bsz+1,bsz*1): bs[body[o:o+bsz]]+=1; tot+=1
    uniq=len(bs); 
    print(k,len(pages),'pages orig',orig,'lzma indiv',indiv,'lzma joint',big,'blocks',tot,'unique',uniq,'%.3f'%(uniq/tot))
