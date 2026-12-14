"""Spot-check synchronized slots and show the authored layers on an offline contact sheet."""
import json
import sqlite3
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image,ImageDraw,ImageFont

import palette_compact_registry as compact
import palette_partner_registry as registry
import palette_frac_encode as char


ROOT=Path(".work/character-rife-6110-complet-20261214-v1")
SAMPLES=(
    ("Marche en plates",("CHFF4G11","WQNJ6G1","WQND3G1","WQNS1G1"),(0,2,4,8)),
    ("Attaque avec épée et bouclier",("CHFB1A1","WQNJ6A1","WQNC0A1","WQNS0A1"),(0,2,4)),
    ("Attaque à deux armes",("CHFB2A7","WQNJ6A7","WQNS0OA7","WQNS1A7"),(0,2,4)),
)


def load(ref,leaf):
    row=json.loads((ROOT/"per-shard"/f"{ref}.json").read_bytes())
    assert row["output"],ref
    data=(ROOT/"shards"/row["output"]["registry"]).read_bytes()
    leaf.write_bytes(compact.expand(data))
    return registry.inspect(leaf,include_frames=True)["resources"][0]


def sprites(resources,cycle,slot,mode,palette):
    values=[]
    for r in resources:
        cyc=r["cycles"]
        n=cyc[-1][2]
        assert cyc[-1][:2]==[65535,0xf30f]
        active=cyc[cycle]
        inter=cyc[n+cycle][slot]
        k=active[slot] if mode==0 or (mode==1 and inter==65535) else inter if mode==1 else active[(slot+1)%len(active)]
        f=r["frames"][k]
        w,h,x,y,_=f["geometry"]
        img=Image.fromarray(char.decode(f["I"],f["F"],palette))
        values.append((img,-2*x,-2*y))
    return values


def main():
    ptr=json.loads(Path("sprite/index/palette-work-plan.json").read_bytes())
    path=Path(ptr["path"]).resolve()
    with sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True) as db:
        rows=db.execute("SELECT name,rgb_u8_256x3 FROM profile_palettes WHERE name IN ('REF','LATIN1') ORDER BY palette_ordinal").fetchall()
    pal=[]
    for name,rgb in rows:
        p=np.full((256,4),255,dtype=np.uint8)
        p[:,:3]=np.frombuffer(rgb,np.uint8).reshape((256,3))
        p[:2,:3]=0
        p[:2,3]=(0,128)
        pal.append((name,p))
    audit={}
    previews=[]
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        leaf=Path(temp)/"inspect.registry"
        for title,refs,cycles in SAMPLES:
            resources=[load(r,leaf) for r in refs]
            events=[]
            for c in cycles:
                seqs=[r["cycles"][c] for r in resources]
                lengths=[len(x) for x in seqs]
                for k in range(min(lengths)):
                    inter=[r["cycles"][r["cycles"][-1][2]+c][k]!=65535 for r in resources]
                    events.append(dict(cycle=c,slot=k,layers_interpolated=inter,cycle_lengths=lengths))
            audit[title]=dict(resources=refs,checked=len(events),fully_interpolated=sum(all(e["layers_interpolated"]) for e in events),
                              mixed=sum(any(e["layers_interpolated"]) and not all(e["layers_interpolated"]) for e in events),
                              native=sum(not any(e["layers_interpolated"]) for e in events),
                              equal_cycle_lengths=all(len(set(e["cycle_lengths"]))==1 for e in events),events=events)
            choices=[e for e in events if all(e["layers_interpolated"]) and e["slot"] in (3,5,7)]
            if not choices:
                choices=[e for e in events if any(e["layers_interpolated"])]
            assert choices,title
            e=choices[0]; c,k=e["cycle"],e["slot"]
            values=[sprites(resources,c,k,m,p) for _,p in pal for m in range(3)]
            coords=[(x,y,x+im.width,y+im.height) for layers in values for im,x,y in layers]
            left,top,right,bottom=(min(a[0] for a in coords)-4,min(a[1] for a in coords)-4,
                                   max(a[2] for a in coords)+4,max(a[3] for a in coords)+4)
            images=[]
            for layers in values:
                medium=Image.new("RGBA",(right-left,bottom-top))
                for im,x,y in layers:
                    medium.alpha_composite(im,(x-left,y-top))
                images.append(medium.resize((medium.width*2,medium.height*2),Image.Resampling.NEAREST))
            previews.append((title,c,k,refs,images))
    w=max(155,max(items[0].width for *_,items in previews)+12)
    heights=[r[-1][0].height+51 for r in previews]
    board=Image.new("RGB",(6*w+40,142+sum(heights)),"#1e242c")
    draw=ImageDraw.Draw(board)
    font=lambda n,b=False: ImageFont.truetype("C:/Windows/Fonts/"+("segoeuib.ttf" if b else "segoeui.ttf"),n)
    fg="#f0f3f5"
    draw.text((20,13),"0x6110 · poses avec équipement",font=font(28,True),fill=fg)
    draw.text((20,57),"Composition hors jeu à partir des centres BAM · ordre des couches indicatif",font=font(17),fill="#bac5d2")
    for col in range(6):
        x=20+(col+.5)*w
        draw.text((x,101),pal[col//3][0]+" · "+("Native gauche","RIFE","Native droite")[col%3],anchor="mm",font=font(16,True),fill=fg)
    y=128
    for (title,c,k,refs,images),h in zip(previews,heights,strict=True):
        draw.text((20,y),f"{title} · cycle {c}, slot {k}",font=font(18,True),fill=fg)
        draw.text((20,y+23)," · ".join(refs),font=font(15),fill="#bac5d2")
        for col,im in enumerate(images):
            x=20+col*w
            draw.rectangle((x+1,y+45,x+w-2,y+h-5),fill="#2c343f")
            board.paste(im,(x+(w-im.width)//2,y+45),im)
        y+=h
    board.save(ROOT/"planche-equipements.png",optimize=True)
    (ROOT/"audit-equipements.json").write_text(json.dumps(audit,indent=1,ensure_ascii=False)+"\n",encoding="utf-8")
    print({k:{a:b for a,b in v.items() if a!="events"} for k,v in audit.items()})


if __name__=="__main__":
    main()
