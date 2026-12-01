import json
import sys
from collections import Counter
from pathlib import Path

import cv2
from PIL import Image, ImageDraw
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def align():
    rows = []
    for old in sorted((ROOT/"images").glob("*-vanilla.png")):
        id_ = old.stem.removesuffix("-vanilla")
        new = old.with_name(id_+"-hd.png")
        if not new.exists() or id_.startswith("ui-"):
            continue
        a,b = (cv2.imread(str(p), cv2.IMREAD_GRAYSCALE) for p in (old,new))
        if a is None or b is None or a.shape != b.shape:
            rows.append(dict(id=id_, status="dimensions"))
            continue
        a,b = (cv2.GaussianBlur(m,(5,5),1.2) for m in (a,b))
        h,w = a.shape
        votes = []
        pad = 15
        radius = 68
        for y in range(175,h-160,202):
            for x in range(175,w-160,236):
                region = a[y-radius:y+radius,x-radius:x+radius]
                if np.std(region)<10:
                    continue
                search = b[y-radius-pad:y+radius+pad,x-radius-pad:x+radius+pad]
                scores = cv2.matchTemplate(search,region,cv2.TM_CCOEFF_NORMED)
                _,score,_,(dx,dy) = cv2.minMaxLoc(scores)
                if score>=.80:
                    votes.append((dx-pad,dy-pad))
        rank = Counter(votes).most_common()
        offset,count = rank[0] if rank else (None,0)
        status = "aligné" if count>=4 and count>=len(votes)*.75 else "à revoir"
        rows.append(dict(id=id_,status=status,offset=offset,concordants=count,points=len(votes)))
        if status == "aligné" and offset != (0,0):
            dx,dy = offset
            box = (max(-dx,0),max(-dy,0),w-max(dx,0),h-max(dy,0))
            (ROOT/"alignes").mkdir(exist_ok=True)
            Image.open(old).crop(box).save(ROOT/"alignes"/old.name)
            Image.open(new).crop(tuple(z+k for z,k in zip(box,(dx,dy,dx,dy)))).save(ROOT/"alignes"/new.name)
    (ROOT/"alignement.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding="utf-8")
    for row in rows:
        print(row)


def video(pattern, name):
    files = sorted(ROOT.glob(pattern))
    positions = [0.5,1.1,1.5,1.8,2.15,2.55,3.1,3.8,4.7,5.6,6.8,8]
    if not files:
        return
    sheet = Image.new("RGB",(len(positions)*180, len(files)*125),"#252525")
    draw = ImageDraw.Draw(sheet)
    for j, path in enumerate(files):
        cap = cv2.VideoCapture(str(path))
        for k,sec in enumerate(positions):
            cap.set(cv2.CAP_PROP_POS_MSEC, sec*1000)
            ok, frame = cap.read()
            if not ok:
                continue
            img = cv2.resize(frame, (178,95), interpolation=cv2.INTER_AREA)
            sheet.paste(Image.fromarray(cv2.cvtColor(img,cv2.COLOR_BGR2RGB)),(k*180,j*125))
            draw.text((k*180+3,j*125+96),str(sec),fill="white")
        cap.release()
        draw.text((3,j*125+109),path.stem,fill="white")
    sheet.save(ROOT/name,quality=91)


if __name__ == "__main__":
    align() if len(sys.argv) == 1 else video(*sys.argv[1:])
