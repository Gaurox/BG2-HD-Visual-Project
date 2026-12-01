"""Regenerate gallery poses from the live sprite catalog and pristine BAMs."""
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent/"pipeline"/"scripts"))
from build_graphics_inventory import KeyIndex
from palette_oracle import read_bam_p8
from palette_partner_registry import inspect
from palette_q3m_partners import PROFILE_BYTES, Profile
from run_creature_sprite_x2 import read_sealed_catalog_index

GAME = Path("G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition")
STOCK = Path("G:/AI/BG2_Vanilla_23534562")
SITE = Path("G:/AI/bg2-hd-website")
OUT = ROOT/"poses"
OUT.mkdir(exist_ok=True)


def compact_frame(raw, ordinal, index):
    magic,version,scale,packed,expanded = struct.unpack_from("<8s4I",raw)
    if (magic,version,scale) != (b"IEECSZN\0",10,2):
        raise ValueError("registre compact inconnu")
    metadata = zlib.decompress(raw[24:24+packed])
    if len(metadata) != expanded:
        raise ValueError("métadonnées compactes tronquées")
    _,legacy,_,count,_,kind,rule = struct.unpack_from("<8s6I",metadata)
    if legacy != 7 or rule != 3:
        raise ValueError(f"V10 / V{legacy} à vérifier")
    pos,payload = 32,24+packed
    for ri in range(count):
        name,sha,nframes,ncycles = struct.unpack_from("<8s32sII",metadata,pos)
        pos += 48
        profile_data = metadata[pos:pos+PROFILE_BYTES]
        pos += PROFILE_BYTES
        for fi in range(nframes):
            w,h,cx,cy,tr,ic,flags,_,size = struct.unpack_from("<HHhhBBBBI",metadata,pos)
            fsize,fc = struct.unpack_from("<IB",metadata,pos+560)
            pos += 568
            if (ri,fi) == (ordinal,index):
                def decode(offset,n,codec):
                    block = raw[offset:offset+n]
                    values = zlib.decompress(block) if codec==2 else block
                    if codec not in (0,2) or len(values)!=w*h*4:
                        raise ValueError("plan compact invalide")
                    return np.frombuffer(values,np.uint8).reshape(2*h,2*w)
                pixels = decode(payload,size,ic)
                blends = decode(payload+size,fsize,fc) if flags else np.zeros_like(pixels)
                pk = struct.unpack_from("<I",profile_data)[0]
                colors = np.frombuffer(profile_data,np.uint8,count=1024,offset=4).reshape(256,4)
                partners = np.frombuffer(profile_data,np.uint8,count=1024,offset=1028).reshape(256,4)
                profile = Profile(pk,colors,np.zeros((6,256,3),np.uint8),partners)
                return (name.rstrip(b"\0").decode(),sha.hex(),profile,
                        dict(geometry=(w,h,cx,cy,tr),I=pixels,F=blends))
            payload += size+fsize
        for _ in range(ncycles):
            slots, = struct.unpack_from("<I",metadata,pos)
            pos += (1+slots)*4
    raise ValueError("image absente du registre")


path = GAME/"iee-assets/creature-sprites/CreatureSprites-XN.catalog"
catalog_sha = hashlib.sha256(path.read_bytes()).hexdigest()
catalog = read_sealed_catalog_index(path, catalog_sha)
routes = {(r["animation_id"], r["resref"]): r for r in catalog["directory"]}
base = KeyIndex(STOCK)
rows = []
for item in json.loads((ROOT/"_production"/"inventaire-site.json").read_text(encoding="utf-8")):
    if not 11 <= item["id"] <= 28:
        continue
    published = (SITE/item["assets"][0]).parents[1]/"comparison.json"
    if not published.exists():
        continue
    meta = json.loads(published.read_text(encoding="utf-8"))["sprite"]
    id_, ref, index = (meta[k] for k in ("animationId", "resource", "frame"))
    name = meta["name"]
    try:
        route = routes[(id_.upper().replace("0X","0x"),ref)]
        shard = catalog["shards"][route["shard_index"]]
        source = GAME/shard["registry"]
        with source.open("rb") as f:
            _, version = struct.unpack("<8sI", f.read(12))
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest().upper() != shard["sha256"]:
            raise ValueError("registre différent du catalogue")
        if version == 10:
            found,file_sha,profile,target = compact_frame(data,route["resource_ordinal"],index)
        elif version in (7,8):
            reg = inspect(source, include_frames=True)
            entry = reg["resources"][route["resource_ordinal"]]
            found,file_sha,profile,target = (entry["resref"],entry["source_sha256"],
                                              entry["profile"],entry["frames"][index])
        else:
            raise ValueError(f"profil V{version} à vérifier")
        if found != ref:
            raise ValueError("mauvaise route")
        raw = base.resolve(base.by_key[(ref,1000)])
        bam = read_bam_p8(raw)
        if file_sha not in {hashlib.sha256(x).hexdigest() for x in (raw,bam["canonical"])}:
            raise ValueError("BAM différent du témoin attendu")
        f = bam["frames"][index]
        w,h,cx,cy,tr = target["geometry"]
        if (w,h,cx,cy,tr) != (f["width"],f["height"],f["center_x"],f["center_y"],bam["transparent"]):
            raise ValueError("géométrie native différente")
        pal = np.column_stack([bam["palette_rgb"], np.full(256,255,dtype=np.uint8)])
        pal[tr,3] = 0
        pal[1] = (0,0,0,118)
        vanilla = Image.fromarray(pal[f["indices"]], "RGBA").resize((2*w,2*h), Image.Resampling.NEAREST)
        rep = profile.decode(target["I"],target["F"],pal)
        if "A" in target:
            rep[...,3] = (rep[...,3].astype(np.uint16)*target["A"].astype(np.uint16)//255).astype(np.uint8)
        hd = Image.fromarray(rep, "RGBA")
        out_id = "pose-"+str(item["id"])
        for side,img in (("vanilla", vanilla), ("hd", hd)):
            box = Image.new("RGB",(2*w+32,2*h+32),"#1d1b19")
            box.paste(img,(16,16),img)
            box.save(OUT/f"{out_id}-{side}.png")
        note = f"{ref} · image {index} · catalogue installé V{version}. Palette de base du BAM et même centre d’image."
        rows.append([item["id"],out_id,name,note,"ok",shard["sha256"]])
        print(f"{ref} {index} V{version} OK",flush=True)
    except (KeyError, IndexError, ValueError, RuntimeError) as e:
        rows.append([item["id"],None,name,str(e),"à revoir",None])
        print(f"{ref} {index} {e}",flush=True)
(ROOT/"_production"/"poses.json").write_text(json.dumps({"catalogue":catalog_sha,"poses":rows},ensure_ascii=False,indent=2),encoding="utf-8")
