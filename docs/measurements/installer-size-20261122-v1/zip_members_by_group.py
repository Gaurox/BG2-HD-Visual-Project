import zipfile,collections,os
z=zipfile.ZipFile('G:/AI/BG2_Upscale/releases/BG2-HD-Upscale/dist-local/alpha14-complete-20261122-v2/BG2HD-0.1.0-alpha.14-windows-local-alpha-deflate.zip')
a=collections.defaultdict(lambda:[0,0,0,collections.Counter()])
for i in z.infolist():
    p=i.filename
    parts=p.split('/')
    k='/'.join(parts[:3]) if parts[0]=='bg2hd' and len(parts)>2 else parts[0]
    if 'payload' in p:
        k=parts[2] if len(parts)>3 else p
        k=k.split('-')[0] if k.startswith(('animation','map','overlay','paperdolls','sprites','ui','effects')) else k
        ext=os.path.splitext(p)[1].lower()
        k=k+' '+ext
    r=a[k]; r[0]+=1; r[1]+=i.file_size; r[2]+=i.compress_size; r[3][i.compress_type]+=1
tot=sum(v[2] for v in a.values())
for k,(n,u,c,t) in sorted(a.items(),key=lambda t:-t[1][2])[:22]:
    print(f'{k[:60]:60s} n={n:6d} raw={u/2**30:7.3f}G zip={c/2**30:7.3f}G {100*c/max(u,1):5.1f}% {dict(t)}')
print('total zip',tot/2**30)
