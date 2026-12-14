"""Metadata-only workload inventory for Character world BAMs."""
import collections
import hashlib
import json
import struct
import time
import zlib
from pathlib import Path

import run_creature_sprite_x2 as registry
import palette_registry as v6

WORK = Path(".work")
OUT = WORK / "character-rife-6110-complet-20261214-v1"
AUTHORITY = Path("output/characters-xbr-gpu-q3m-cpu-20261207-v1/candidat.json")
ACTIVE = WORK / "chfb1g11-rife-6110-steam-dev-20261214-v1/report.json"
TARGET = "0x6110"
WALK = "CHFB1G11"


def published():
    active = json.loads(ACTIVE.read_bytes())
    catalog = Path(active["parent_catalog"])
    return catalog, registry.read_sealed_catalog_index(catalog, active["catalog_sha256"])


def layers(ref):
    if ref.startswith(("WQNZW", "WQNH6")):
        return "hors-équipement"
    if ref.startswith(("CHFB1", "CHFB2", "CHFB3", "CHFF4")):
        return "corps"
    return "équipement"


def closure(ref, cycle):
    # Character base/overlay formats share the orientation banks.
    action = ref[5:]
    return ((action == "G11" and cycle < 9) or
            (action == "G1" and (9 <= cycle < 18 if ref.startswith("C") else cycle < 36)) or
            (action == "G12" and 18 <= cycle < 27) or
            (action == "G13" and 27 <= cycle < 36))


def meta_from_file(path, include_planes=False):
    with path.open("rb") as stream:
        header=stream.read(24)
        magic,version,scale,n,n_raw=struct.unpack("<8s4I",header)
        assert (magic,version,scale)==(b"IEECSZN\0",10,2),path
        compressed=stream.read(n)
        meta=zlib.decompress(compressed)
        assert len(meta)==n_raw
        return meta, stream.read() if include_planes else None


def unpack(meta):
    assert struct.unpack_from("<8s6I",meta)==(registry.XN_REGISTRY_MAGIC,6,2,1,0xffff,1,1)
    name,source,nf,nc=struct.unpack_from("<8s32sII",meta,32)
    assert 2*nc+1 <= registry.MAX_CYCLES_PER_RESOURCE, (name,nc)
    stop=80+nf*v6.FRAME_BYTES
    desc=list(v6.FRAME.iter_unpack(meta[80:stop]))
    cycles=[]
    pos=stop
    for _ in range(nc):
        size,=struct.unpack_from("<I",meta,pos)
        pos+=4
        cycles.append(struct.unpack_from(f"<{size}I",meta,pos))
        pos+=size*4
    assert pos==len(meta)
    return name.rstrip(b"\0").decode(),source.hex(),desc,cycles


def bounds(geo):
    return (-2*geo[2],-2*geo[3],2*(geo[0]-geo[2]),2*(geo[1]-geo[3]))


def extent(a,b):
    l,t,r,d=bounds(a)
    ll,tt,rr,dd=bounds(b)
    return max(128,((max(r,rr)-min(l,ll)+48+63)//64)*64),max(128,((max(d,dd)-min(t,tt)+48+63)//64)*64)


def inspect_ref(ref, record, directory):
    path=directory / Path(record["registry"]).name
    meta,_=meta_from_file(path)
    name,source,desc,cycles=unpack(meta)
    assert name==ref
    pairs=set()
    slots=0
    for c,seq in enumerate(cycles):
        if len(seq)<2:
            continue
        following=seq[1:]+seq[:1] if closure(ref,c) else seq[1:]
        for i,j in zip(seq,following):
            if desc[i][:2]==(1,1) and desc[j][:2]==(1,1):
                continue
            slots+=1
            if i!=j:
                pairs.add((i,j))
    shapes=collections.Counter(extent(desc[i],desc[j]) for i,j in pairs)
    return dict(ref=ref,sha256=record["sha256"],source_sha256=source,frames=len(desc),slots=slots,
                unique_index_pairs=len(pairs),shape_pairs={f"{w}x{h}":n for (w,h),n in sorted(shapes.items())},
                pair_pixels=sum(w*h*n for (w,h),n in shapes.items()))


def main():
    work_start=time.perf_counter()
    OUT.mkdir(exist_ok=True)
    catalog,active=published()
    authority=json.loads(AUTHORITY.read_bytes())["resources"]
    codes={a["animation_id"] for a in active["animations"] if a["owner"]==1}
    target=[r for r in active["directory"] if r["animation_id"]==TARGET]
    target_refs={r["resref"] for r in target}
    exclude=sorted(r for r in target_refs if layers(r)=="hors-équipement")
    target_refs-=set(exclude)
    assert len(target_refs)==628 and len(exclude)==28
    world_refs={r["resref"] for r in active["directory"] if r["animation_id"] in codes}
    world_refs &= authority.keys()
    stats={}
    for i,ref in enumerate(sorted(world_refs,key=lambda x:(x not in target_refs,x)),1):
        try:
            stats[ref]=inspect_ref(ref,authority[ref],catalog.parent)
        except Exception as e:
            if ref in target_refs: raise
            stats[ref]=dict(ref=ref,error=f"{type(e).__name__}: {e}")
        if i==len(target_refs):
            (OUT/"target-plan.json").write_text(json.dumps({k:stats[k] for k in sorted(target_refs)},indent=1)+"\n",encoding="utf-8")
            print("Plan 0x6110 prêt",flush=True)
    scopes={}
    for key,refs in (("target",target_refs),("world",world_refs)):
        sums=collections.Counter()
        shapes=collections.Counter()
        for ref in refs:
            row=stats[ref]
            if "error" in row:
                sums["errors"]+=1
                continue
            sums["bams"]+=1
            sums.update({k:row[k] for k in ("frames","slots","unique_index_pairs","pair_pixels")})
            shapes.update(row["shape_pairs"])
        scopes[key]=dict(sums,shapes=dict(shapes))
    result=dict(target=TARGET,walk_retained=WALK,excluded=exclude,character_ids=sorted(codes),scopes=scopes,
                failed_refs=[r for r in stats.values() if "error" in r],seconds=round(time.perf_counter()-work_start,2))
    (OUT/"inventory.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("failed_refs","character_ids")}),flush=True)


if __name__=="__main__":
    main()
