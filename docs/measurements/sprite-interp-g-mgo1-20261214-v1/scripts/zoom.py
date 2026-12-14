import sys, numpy as np
from PIL import Image, ImageDraw
from pathlib import Path
d=Path(__file__).resolve().parent; c=int(sys.argv[1]); bgc=(40,44,38)
L=lambda v,p: np.array(Image.open(d/f'cycle{c}/var_{v}/p_{p:04d}.png'))
n=len(list((d/f'cycle{c}/var_Q').glob('*.png')))//2
q=[L('Q',2*k) for k in range(n)]
diff=[(np.abs(q[k].astype(int)-q[(k+1)%n].astype(int)).sum(-1)>40).sum() for k in range(n)]
ks=sorted(np.argsort(diff)[-3:])
a=np.any([x[...,3]>0 for x in q],0); ys,xs=np.where(a); y0,y1,x0,x1=ys.min()-2,ys.max()+3,xs.min()-2,xs.max()+3
S=4; cols=[('Q',0,'source k'),('A',1,'A recette'),('B',1,'B palette'),('C',1,'C alpha Topaz'),('Q',2,'source k+1')]
W,H=(x1-x0)*S,(y1-y0)*S
img=Image.new('RGB',(W*len(cols),(H+18)*len(ks)),(15,15,15)); dr=ImageDraw.Draw(img)
for r,k in enumerate(ks):
    for j,(v,o,lab) in enumerate(cols):
        p=(2*k+o)%(2*n); im=Image.fromarray(L(v,p)[y0:y1,x0:x1],'RGBA').resize((W,H),Image.NEAREST)
        t=Image.new('RGB',(W,H),bgc); t.paste(im,(0,0),im); img.paste(t,(j*W,r*(H+18)+18))
        dr.text((j*W+4,r*(H+18)+3),f'{lab}  (k={k})',fill='white')
img.save(d/f'zoom-cycle{c}.png'); print(ks, diff)
