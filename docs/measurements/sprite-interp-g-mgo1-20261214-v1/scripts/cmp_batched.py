import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE=Path(__file__).resolve().parent
import palette_partner_registry as leaves
from q3m_family_witnesses import source_plan
GEN=Path(r'G:/AI/BG2_Upscale/docs/measurements/q3m-icewind-full-x2-20261006-v1')
ref,c=sys.argv[1],int(sys.argv[2])
p=next(x for x in source_plan(GEN/'selection.json','monster_icewind')[0] if x['resref']==ref)['profile']
pal=np.column_stack((p.fitting[0],np.full(256,255,np.uint8))); pal[0]=0; pal[1,3]=127
rows=[]
for lab,path in (('cycle par cycle',HERE/'leaves/interp'),('groupe (1 appel)',HERE/'batched/leaves/interp')):
    r=leaves.inspect(path/f'{ref}.registry',include_frames=True)['resources'][0]
    rows.append((lab,[r['frames'][i] for i in r['cycles'][c][1:16:2]]))
allf=[f for _,fr in rows for f in fr]
x0=min(-2*f['geometry'][2] for f in allf); y0=min(-2*f['geometry'][3] for f in allf)
x1=max(2*(f['geometry'][0]-f['geometry'][2]) for f in allf); y1=max(2*(f['geometry'][1]-f['geometry'][3]) for f in allf)
W,H=x1-x0,y1-y0; S=3; n=len(rows[0][1])
sheet=Image.new('RGB',(W*S*n,(H*S+16)*2),(40,44,38)); dr=ImageDraw.Draw(sheet)
for r,(lab,fr) in enumerate(rows):
    dr.text((4,r*(H*S+16)+2),lab+' - phases intercalees',fill='white')
    for k,f in enumerate(fr):
        w,h,cx,cy,_=f['geometry']; can=np.zeros((H,W,4),np.uint8)
        can[-2*cy-y0:-2*cy-y0+2*h,-2*cx-x0:-2*cx-x0+2*w]=p.decode(f['I'],f['F'],pal)
        im=Image.fromarray(can,'RGBA').resize((W*S,H*S),Image.Resampling.NEAREST); sheet.paste(im,(k*W*S,r*(H*S+16)+16),im)
sheet.save(HERE/f'cmp-batched-{ref}-cycle{c}.png')
