"""bandes image par image, une ligne par personnage, au moment le plus anime"""
import sys,numpy as np
from PIL import Image
D=sys.argv[1]; z=np.load(D+'/prise.npz'); F=z['F']; C=[(290,420,'fronde S'),(445,360,'marteau S'),(445,460,'epee courte S'),(610,320,'dague+epee M'),(615,470,'baton N'),(790,300,'arc M'),(785,455,'arbalete N'),(965,300,'epee de feu N'),(985,410,'masse L'),(1160,300,'fleau L'),(1160,420,'etoile L')]
R=85; K=17
for part in(0,1):
    rows=[]
    for x,y,n in(C[:6] if part==0 else C[6:]):
        v=F[:,max(0,y-R-20):y+R-20,x-R:x+R]; m=np.r_[0,np.abs(np.diff(v[...,1].astype(np.int16),axis=0)).mean((1,2))]
        c=np.convolve(m,np.ones(K),'valid')[60:]; s=int(c.argmax())+60; rows.append(np.concatenate(list(v[s:s+K]),1))
    Image.fromarray(np.concatenate(rows,0)).resize((K*2*R*7//10,len(rows)*2*R*7//10),Image.LANCZOS).save(f'{D}/film{part}.png')
