import sys
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(r"G:/AI/BG2_Upscale"); sys.path.insert(0,str(ROOT/"pipeline/scripts"))
from build_water_route1_batch import parse_standalone_tis, parse_wed
from mos_decode import decode_pvrz_page
LIVE=Path(r"G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition/override")
OUT=Path(sys.argv[1]); OX,OY,W,H=9120,3712,1920,2560
def crop(area):
    tis=parse_standalone_tis((LIVE/f"{area}.TIS").read_bytes())["entries"]; w=parse_wed((LIVE/f"{area}.WED").read_bytes())
    memo={}
    pre=area[0]+area[2:]
    def page(n):
        if n not in memo: memo[n]=decode_pvrz_page((LIVE/f"{pre}{n:02}.PVRZ").read_bytes()).convert("RGB")
        return memo[n]
    im=Image.new("RGB",(W,H))
    for c in w["cells"]:
        lx=c["x"]*256-OX; ly=c["y"]*256-OY
        if lx>=W or ly>=H or lx+256<=0 or ly+256<=0: continue
        n,x,y=tis[c["primary"][0]]; im.paste(page(n).crop((x,y,x+256,y+256)),(lx,ly))
    return im
d=crop("AR2800"); n=crop("AR2800N"); d.save(OUT/"ar2800-day.png"); n.save(OUT/"ar2800-night.png")
D=np.asarray(d).astype(float); N=np.asarray(n).astype(float)
for c in range(3):
    k,b=np.polyfit(D[...,c].ravel(),N[...,c].ravel(),1)
    r=N[...,c]-(k*D[...,c]+b); print("ch",c,"night~%.3f*day+%.1f  rms %.1f"%(k,b,np.sqrt((r**2).mean())))
print("mean day",D.mean((0,1)).round(1),"mean night",N.mean((0,1)).round(1))
s=Image.new("RGB",(960,640)); s.paste(d.resize((480,640)),(0,0)); s.paste(n.resize((480,640)),(480,0)); s.save(OUT/"ar2800-day-night.jpg",quality=88)
