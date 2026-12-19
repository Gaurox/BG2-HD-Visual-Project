import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import tempfile
import zlib

import numpy as np
from scipy import ndimage as ndi

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'pipeline/scripts'))
import palette_compact_registry as compact
import palette_partner_registry as leaves
import run_creature_sprite_x2 as reg
from build_graphics_inventory import KeyIndex
from workspace_paths import get_path
from sprite_sdf_registry import planes as sdf_planes

GAME=Path(get_path('bg2ee_game_root',required=True))
SOURCE=ROOT/'releases/BG2-HD-Upscale/release-inputs/creature-sprites-30fps-20261216-v1'
CATALOG='CreatureSprites-XN.catalog'
NONE=65535
BAMS=KeyIndex(GAME)
SDF = None


def add_sdf(frames):
    global SDF
    if SDF is None:
        spec = importlib.util.spec_from_file_location(
            "sdf_trial", ROOT / "docs/measurements/q3m-ankheg-sdf-offline-x2-20261004-v1/sdf_trial.py")
        SDF = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(SDF)
    for frame in frames:
        i = frame['I']
        field = (SDF.reconstruct(i)[0] if np.any(i >= 2)
                 else np.full((i.shape[0] + 12, i.shape[1] + 12), -4, np.float32))
        frame['S'], frame['M'] = sdf_planes(i, field)

def load_leaf(path, expected):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest().upper() != expected:
        raise ValueError(f'Feuille source divergente : {path}')
    decoded=compact.expand(raw) if raw.startswith(compact.MAGIC) else raw
    with tempfile.TemporaryDirectory() as work:
        leaf=Path(work)/'leaf.registry'
        leaf.write_bytes(decoded)
        info=leaves.inspect(leaf,include_frames=True)
    assert info['version'] in (7, 9) and info['resource_count']==1
    return dict(info['resources'][0], version=info['version'])

def native_cycles(res):
    ref=res['resref']
    path=GAME/'override'/f'{ref}.BAM'
    raw=path.read_bytes() if path.is_file() else BAMS.resolve(BAMS.get(ref,1000))
    data,_=reg.canonical_bam(raw)
    if res['source_sha256'].lower() not in {hashlib.sha256(raw).hexdigest(),hashlib.sha256(data).hexdigest()}:
        raw=BAMS.resolve(BAMS.get(ref,1000))
        data,_=reg.canonical_bam(raw)
        assert res['source_sha256'].lower() in {hashlib.sha256(raw).hexdigest(),hashlib.sha256(data).hexdigest()},ref
    return [c['frame_indices'] for c in reg.bam_cycles(data)],struct.unpack_from('<H',data,8)[0]

def index_frame(i,f,geometry,profile):
    i=np.ascontiguousarray(i,dtype=np.uint8)
    f=np.ascontiguousarray(f,dtype=np.uint8)
    n=i[::2,::2].ravel()
    reps=np.full(256,NONE,np.uint16)
    indexes=np.unique(n,return_index=True)
    reps[indexes[0]]=np.minimum(indexes[1],NONE-1)
    return dict(I=i,F=f,geometry=geometry,representatives=reps,dep=profile.dependencies(i,f),guide=i)

def anchor(frame,classes,limit):
    w,h,cx,cy,_=frame['geometry']
    origin=np.array((-2*cy,-2*cx))
    point=np.argwhere(classes[frame['I']]>=limit)
    if not len(point):
        return None
    center=point.mean(0)
    angle=None
    if len(point)>=8:
        eig,vec=np.linalg.eigh(np.cov(point.T))
        if eig[1]>1.35*max(.1,eig[0]):
            axis=vec[:,1]
            angle=math.atan2(axis[0],axis[1])
    return origin,point,center,angle

def between(left,right,t,backdrop,profile,anchors,ids):
    # Keep the native draw rectangle and anchor even if the new material would exceed it.
    assert backdrop['geometry']==left['geometry'],(ids,backdrop['geometry'],left['geometry'])
    A,B=[anchors[j] for j in ids]
    if A is None or B is None:
        return None
    donor=left if t<=.5 else right
    origin,point,center,angle=A if t<=.5 else B
    lp=A[0]+A[2]; rp=B[0]+B[2]
    goal=lp*(1-t)+rp*t-A[0]
    rotation=0.0
    if A[3] is not None and B[3] is not None:
        delta=(B[3]-A[3]+math.pi/2)%math.pi-math.pi/2
        rotation=delta*(t if t<=.5 else t-1)
    cs,sn=math.cos(rotation),math.sin(rotation)
    inv=np.array([[cs,-sn],[sn,cs]])
    shape=left['I'].shape
    moved=np.rint((point-center)@inv+goal).astype(int)
    inside=np.all((moved>=0)&(moved<shape),axis=1).mean()
    if inside < .95:
        return None
    offset=center-inv@goal
    limit=3 if profile.kind==0 else 4
    src_i=donor['I'].copy()
    src_f=donor['F'].copy()
    excluded=profile.classes[src_i]<limit
    src_i[excluded]=0
    src_f[excluded]=0
    dest_i=ndi.affine_transform(src_i,inv,offset,output_shape=shape,order=0,mode='constant',cval=0,prefilter=False)
    dest_f=ndi.affine_transform(src_f,inv,offset,output_shape=shape,order=0,mode='constant',cval=0,prefilter=False)
    if np.count_nonzero(dest_i)<.9*len(point):
        return None
    special=(profile.classes[backdrop['I']]<limit)&(dest_i==0)
    dest_i[special]=backdrop['I'][special]
    dest_f[special]=backdrop['F'][special]
    return index_frame(dest_i,dest_f,left['geometry'],profile)

def rebuild(source,res,stats,out):
    cycles=res['cycles']
    if not cycles or cycles[-1][:2]!=[NONE,0xF30F]:
        stats['sheets_without_interpolation']+=1
        return None
    n=cycles[-1][2]
    assert len(cycles)==2*n+1
    current=cycles[:n]
    table=cycles[n:2*n]
    stock, count=native_cycles(res)
    assert len(stock)==n and all(len(a)==len(b) for a,b in zip(stock,current)),res['resref']
    original=res['frames']
    p=res['profile']
    limit=3 if p.kind==0 else 4
    # Keep only stock frames and build new native hold poses before adding the annex.
    frames=[dict(f,guide=f['I'],dep=np.frombuffer(f['dep'],np.uint8)) for f in original[:count]]
    support={}
    def built(i,j,t,old):
        for k in (i,j):
            if k not in support:support[k]=anchor(original[k],p.classes,limit)
        return between(original[i],original[j],t,original[old],p,support,(i,j))
    new_native=[list(a) for a in stock]
    memo={}
    def add(f):
        key=(f['geometry'],hashlib.blake2b(f['I'].tobytes()+f['F'].tobytes(),digest_size=16).digest())
        if key not in memo:
            memo[key]=len(frames)
            frames.append(f)
        return memo[key]
    for seq,(base,active) in enumerate(zip(stock,current)):
        for s,(i,old) in enumerate(zip(base,active)):
            if i==old: continue
            assert 0<s<len(base)-1 and old>=count and max(i,base[s+1])<count,(res['resref'],seq,s,i,old)
            f=built(i,base[s+1],.5,old)
            if f is not None:
                new_native[seq][s]=add(f)
                stats['native_hold_rebuilt']+=1
            else:
                stats['native_hold_stock_fallback']+=1
    native_count=len(frames)
    new_table=[]
    for seq,(base,active,mids) in enumerate(zip(stock,current,table)):
        patched=[]
        for s,old in enumerate(mids):
            if old==NONE:
                patched.append(NONE)
                continue
            assert s+1<len(base) and base[s]<count and base[s+1]<count,(res['resref'],seq,s)
            i,j,t=base[s],base[s+1],.5
            if active[s]!=base[s]:
                t=.75
            elif active[s+1]!=base[s+1]:
                j=base[s+2]
                t=.25
            assert j<count
            # This slot needs an independent annex frame even if identical to a native hold.
            f=built(i,j,t,old)
            if f is None:
                patched.append(NONE)
                stats['interpolation_stock_fallback']+=1
            else:
                pos=add(f)
                if pos<native_count:
                    pos=len(frames)
                    frames.append(f)
                patched.append(pos)
                stats['interpolation_rebuilt']+=1
        new_table.append(patched)
    assert all(v>=native_count or v==NONE for row in new_table for v in row)
    if res['version']==9:
        add_sdf(frames[count:])
    return write_rebuilt(source, res, stats, out, frames, new_native, new_table)


def rebuild_guarded(source, res, stats, out):
    """Repair only isolated highlights detected in the additional audited families."""
    from audit import check_slot
    from creature_interp_30fps import Palettes

    cycles = res['cycles']
    if not cycles or cycles[-1][:2] != [NONE, 0xF30F]:
        stats['sheets_without_interpolation'] += 1
        return None
    n = cycles[-1][2]
    stock, count = native_cycles(res)
    assert len(stock) == n and len(cycles) == 2*n+1
    current, table = cycles[:n], cycles[n:2*n]
    original = res['frames']
    frames = [dict(f, guide=f['I'], dep=np.frombuffer(f['dep'], np.uint8)) for f in original]
    profile = res['profile']
    palette = profile.source[:, 2::-1] if profile.kind == 0 else Palettes().character
    limit = 3 if profile.kind == 0 else 4
    new_native = [list(row) for row in current]
    new_table = [list(row) for row in table]
    anchors, tested, generated = {}, {}, {}

    def replacement(i, j, t, old):
        key = (i, j, old)
        if key not in tested:
            tested[key] = check_slot(original, profile, palette, i, j, old)[1]
        if not tested[key]:
            return False, old
        stats['guarded_isolated_texels'] += tested[key]
        key = (i, j, old, t)
        if key not in generated:
            for k in (i, j):
                if k not in anchors:
                    anchors[k] = anchor(original[k], profile.classes, limit)
            result = None
            if original[old]['geometry'] == original[i]['geometry']:
                result = between(original[i], original[j], t, original[old], profile, anchors, (i, j))
            generated[key] = None if result is None else len(frames)
            if result is not None:
                frames.append(result)
        return True, generated[key]

    for seq, (base, active, mids) in enumerate(zip(stock, current, table, strict=True)):
        for slot, old in enumerate(active):
            i = base[slot]
            if old == i or i == NONE or old == NONE or slot+1 >= len(base):
                continue
            j = base[slot+1]
            if max(i, j) >= count:
                continue
            # Native holds must remain below the first annex-frame index in the
            # runtime. Keep existing holds or restore the original native pose.
            isolated = check_slot(original, profile, palette, i, j, old)[1]
            if isolated:
                new_native[seq][slot] = i
                stats['guarded_native_fallback'] += 1
                stats['guarded_isolated_texels'] += isolated
        for slot, old in enumerate(mids):
            if old == NONE or not base:
                continue
            i, j, t = base[slot], base[(slot+1) % len(base)], .5
            if active[slot] != i:
                t = .75
            elif slot+2 < len(base) and active[slot+1] != j:
                j, t = base[slot+2], .25
            if max(i, j) >= count:
                continue
            changed, pos = replacement(i, j, t, old)
            if changed:
                new_table[seq][slot] = NONE if pos is None else pos
                stats['guarded_interpolation_fallback' if pos is None else 'guarded_interpolation_rebuilt'] += 1
    if new_native == current and new_table == table:
        return None

    def compact_indices():
        native = set(range(count)) | {i for row in new_native for i in row if i != NONE}
        annex = {i for row in new_table for i in row if i != NONE}
        assert not native & annex
        return sorted(native) + sorted(annex)

    # Avoid keeping unreferenced old intermediate frames after a replacement.
    ordered = compact_indices()
    if sum(frames[i]['I'].size for i in ordered) > reg.maximum_registry_bytes(2):
        # A newly generated frame shared with an unchanged old intermediate may
        # still increase the sheet size. Use native poses for those extra slots.
        for row in new_table:
            for slot, i in enumerate(row):
                if i != NONE and i >= len(original):
                    row[slot] = NONE
                    stats['guarded_interpolation_rebuilt'] -= 1
                    stats['guarded_interpolation_fallback'] += 1
                    stats['guarded_size_fallback'] += 1
        ordered = compact_indices()
    assert sum(frames[i]['I'].size for i in ordered) <= reg.maximum_registry_bytes(2)
    if res['version'] == 9:
        add_sdf([frames[i] for i in ordered if i >= len(original)])
    remap = {i: new for new, i in enumerate(ordered)}
    remap[NONE] = NONE
    new_native = [[remap[i] for i in row] for row in new_native]
    new_table = [[remap[i] for i in row] for row in new_table]
    return write_rebuilt(source, res, stats, out, [frames[i] for i in ordered], new_native, new_table)


def write_rebuilt(source, res, stats, out, frames, new_native, new_table):
    n = len(new_native)
    p = res['profile']
    with tempfile.TemporaryDirectory(dir=out) as td:
        leaf=Path(td)/'corrected.registry'
        report=leaves.write(leaf,[dict(resref=res['resref'],source_sha256=res['source_sha256'],frames=frames,
                                     cycles=new_native+new_table+[[NONE,0xF30F,n]])],p,version=res['version'])
        data=compact.compact(leaf.read_bytes())
    sha=hashlib.sha256(data).hexdigest().upper()
    if sha==source['sha256']:
        stats['sheets_identical']+=1
        return None
    target=out/'shards'/reg.catalog_shard_filename(sha)
    if not target.is_file():target.write_bytes(data)
    if not report['frame_count'] or report['index_bytes']>reg.MAX_LAZY_FRAME_INDEX_BYTES:
        raise ValueError(f'payload limits: {res["resref"]}')
    stats['sheets_corrected']+=1
    return dict(sha256=sha,crc32=zlib.crc32(data)&0xffffffff,resource_count=1,
                frame_count=report['frame_count'],index_bytes=report['index_bytes'],registry_bytes=len(data))
