import sys,json
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
import palette_partner_registry as leaves
ref,c=sys.argv[1],int(sys.argv[2])
r=leaves.inspect(HERE/'leaves/interp'/f'{ref}.registry',include_frames=True)['resources'][0]
from q3m_family_witnesses import source_plan
GEN=Path(r'G:/AI/BG2_Upscale/docs/measurements/q3m-icewind-full-x2-20261006-v1')
p=next(x for x in source_plan(GEN/'selection.json','monster_icewind')[0] if x['resref']==ref)['profile']; pal=np.column_stack((p.fitting[0],np.full(256,255,np.uint8))); pal[0]=0; pal[1,3]=127
tl=r['cycles'][c][:12]; fr=[r['frames'][i] for i in tl]
x0=min(-2*f['geometry'][2] for f in fr); y0=min(-2*f['geometry'][3] for f in fr)
x1=max(2*(f['geometry'][0]-f['geometry'][2]) for f in fr); y1=max(2*(f['geometry'][1]-f['geometry'][3]) for f in fr)
W,H=x1-x0,y1-y0; S=3; sheet=Image.new('RGB',(W*S*len(fr),H*S),(40,44,38))
for n,f in enumerate(fr):
    w,h,cx,cy,_=f['geometry']; can=np.zeros((H,W,4),np.uint8)
    can[-2*cy-y0:-2*cy-y0+2*h, -2*cx-x0:-2*cx-x0+2*w]=p.decode(f['I'],f['F'],pal)
    im=Image.fromarray(can,'RGBA').resize((W*S,H*S),Image.Resampling.NEAREST); sheet.paste(im,(n*W*S,0),im)
sheet.save(HERE/f'check-{ref}-cycle{c}.png'); print(tl)
