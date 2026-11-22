import json,random,sys,collections
sys.path.insert(0,'G:/AI/BG2_Upscale/docs/measurements/installer-size-20261122-v1')
import importlib.util
spec=importlib.util.spec_from_file_location('sw','C:/Users/Adrien/AppData/Local/Temp/claude/3f4eb2858c173f48/1dc81642-0c16-4481-8e67-5e612f2a4b43/scratchpad/rdo_sweep.py')
src=open(spec.origin).read().split("pages=[f'A3000")[0]; ns={}; exec(src,ns); run=ns['run']
R='G:/AI/BG2_Upscale/'
r=[x for x in json.load(open(R+'docs/measurements/installer-size-20261122-v1/survey_bc.json')) if x['k']=='map' and '::' not in x['p']]
random.seed(42); smp=random.sample(r,45)
out=collections.defaultdict(lambda:[0,0,0,0,[]])
for x in smp:
    for name,(T,offs) in {'T16/4':(16,'4'),'T64/10':(64,'10')}.items():
        a,b,ps=run(R+x['p'],T,offs); k=(name,x['fmt']); o=out[k]; o[0]+=a; o[1]+=b; o[2]+=1; o[4].append(ps)
tot={}
for (name,fmt),(a,b,n,_,ps) in sorted(out.items()):
    print(f'{name} fmt{fmt}: n={n} size {100*b/a:.1f}%  PSNR mean {sum(ps)/len(ps):.1f} min {min(ps):.1f}')
    tot.setdefault(name,[0,0]); tot[name][0]+=a; tot[name][1]+=b
for k,(a,b) in tot.items(): print(k,'overall size %.1f%%'%(100*b/a))
