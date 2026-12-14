import collections
import concurrent.futures
import functools
import hashlib
import json
import sqlite3
import struct
import time
import zlib
from pathlib import Path

import numpy as np
from scipy import ndimage, spatial
import torch
import tensorrt as trt

import creature_interp_30fps as recipe
import palette_frac_encode as char
import palette_registry as v6
from palette_q3m_partners import Profile


import inventory
import build_engines as engines


ROOT=inventory.OUT
LOGGER=trt.Logger(trt.Logger.WARNING)
RUNTIME=trt.Runtime(LOGGER)
REG=recipe.registry
NONE=recipe.NONE
PALETTE_PLAN=Path("sprite/index/palette-work-plan.json")
EXISTING_ENGINE=Path(".work/chfb1g11-rife-6110-20261214-v1/motion.engine")


def atomic_json(path,data):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,indent=1,ensure_ascii=False)+"\n",encoding="utf-8")
    temp.replace(path)


def palette_data():
    plan=Path(json.loads(PALETTE_PLAN.read_bytes())["path"])
    db=sqlite3.connect(plan.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    rows=db.execute("SELECT name,rgb_u8_256x3,sha256 FROM profile_palettes ORDER BY palette_ordinal").fetchall()
    fitting=np.stack([np.frombuffer(raw,np.uint8).reshape(256,3) for _,raw,_ in rows])
    assert fitting.shape==(6,256,3) and rows[0][0]=="REF"
    ids=np.arange(256,dtype=np.uint8).repeat(8)[None]
    fs=np.tile(np.arange(8,dtype=np.uint8),256)[None]
    fs[:,char.successors()[ids[0]]==ids[0]]=0
    rgb=np.stack([char.decode(ids,fs,pa)[0] for pa in fitting]).transpose(1,0,2).copy()
    rgb[:16]=0
    partners=np.repeat(np.arange(256,dtype=np.uint8)[:,None],4,axis=1)
    partners[:,0]=char.successors()
    return db, rows, fitting, rgb, partners


class Fit:
    def __init__(self,fitting):
        self.tables={}
        for cls in np.unique(char.CLASS_TABLE):
            if cls<4:
                continue
            i,f=char.candidates(int(cls))
            samples=np.stack([recipe.to_oklab(char.decode(i[None],f[None],p)[0]) for p in fitting],axis=1).reshape(len(i),18)
            _,first=np.unique(samples,axis=0,return_index=True)
            first=np.sort(first)
            self.tables[cls]=(i[first],f[first],samples[first],spatial.cKDTree(samples[first]))

    def encode(self,guide,targets):
        i=guide.copy()
        f=np.zeros_like(i)
        mask=guide>=4
        labs=recipe.to_oklab(targets[:,mask,:]*255).transpose(1,0,2).reshape(-1,18)
        classes=char.CLASS_TABLE[guide[mask]]
        output_i=i[mask]
        output_f=f[mask]
        for cls in np.unique(classes):
            take=classes==cls
            ic,fc,features,tree=self.tables[cls]
            if len(ic)==1:
                output_i[take],output_f[take]=ic[0],fc[0]
                continue
            dst,ix=tree.query(labs[take],k=2)
            index=ix[:,0]
            tie=np.abs(dst[:,0]-dst[:,1])<1e-10
            if tie.any():
                distances=np.square(labs[take][tie,None,:]-features[None,:,:]).sum(axis=-1)
                index[tie]=distances.argmin(axis=1)
            output_i[take],output_f[take]=ic[index],fc[index]
        i[mask],f[mask]=output_i,output_f
        dep=char.dependency_mask(i,f)
        char.check_contract(guide,i,f,dep)
        return i,f,dep


class Motion:
    def __init__(self,d,lut):
        file=ROOT/f"motion-{d}.engine"
        if d == 256 and not file.exists():
            file=EXISTING_ENGINE
        self.engine=RUNTIME.deserialize_cuda_engine(file.read_bytes())
        assert self.engine
        self.ctx=self.engine.create_execution_context()
        self.stream=torch.cuda.Stream()
        self.host=[torch.empty((d,d),dtype=torch.int16,pin_memory=True) for _ in range(2)]
        self.keys=[torch.empty((d,d),device="cuda",dtype=torch.int32) for _ in range(2)]
        self.guide=[torch.empty((d,d),device="cuda",dtype=torch.uint8) for _ in range(2)]
        self.host_guide=[torch.empty((d,d),dtype=torch.uint8,pin_memory=True) for _ in range(2)]
        self.host_targets=torch.empty((6,d,d,3),dtype=torch.float32,pin_memory=True)
        self.host_indices=torch.empty((2,d,d),dtype=torch.uint8,pin_memory=True)
        self.host_mask=torch.empty((d,d),dtype=torch.bool,pin_memory=True)
        keys=("img0","img1")
        for k in keys:
            assert self.ctx.set_input_shape(k,(1,3,d,d))
        assert not self.ctx.infer_shapes()
        self.trt_tensors={}
        for k in range(self.engine.num_io_tensors):
            name=self.engine.get_tensor_name(k)
            assert self.engine.get_tensor_dtype(name)==trt.DataType.FLOAT
            t=torch.empty(tuple(self.ctx.get_tensor_shape(name)),device="cuda",dtype=torch.float32)
            assert self.ctx.set_tensor_address(name,t.data_ptr())
            self.trt_tensors[name]=t
        self.lut=lut
        with torch.cuda.stream(self.stream):
            self.stream.wait_stream(torch.cuda.default_stream())
            for k in self.keys:
                k.zero_()
            for g in self.guide:
                g.zero_()
            self._compute()
        self.stream.synchronize()
        self.graph=torch.cuda.CUDAGraph()
        with torch.cuda.graph(self.graph,stream=self.stream):
            self._compute()

    def _compute(self):
        d=self.keys[0].shape[0]
        rgb=[self.lut.index_select(0,k.reshape(-1)).reshape(d,d,6,3).permute(2,3,0,1).contiguous()
             for k in self.keys]
        self.trt_tensors["img0"].copy_(rgb[0][:1])
        self.trt_tensors["img1"].copy_(rgb[1][:1])
        assert self.ctx.execute_async_v3(self.stream.cuda_stream)
        gl,gr,mask=(self.trt_tensors[k] for k in engines.FIELDS)
        sample=torch.nn.functional.grid_sample
        warp=[sample(a,g.expand(6,-1,-1,-1),mode="bilinear",padding_mode="border",align_corners=True)
              for a,g in zip(rgb,(gl,gr),strict=True)]
        self.targets=(warp[0]*mask+warp[1]*(1-mask)).clamp(0,1).permute(0,2,3,1)
        self.guides=torch.cat([sample(a[None,None].float(),g,mode="nearest",padding_mode="border",
                                     align_corners=True)[0].to(torch.uint8)
                               for a,g in zip(self.guide,(gl,gr),strict=True)])
        self.prefer_left=mask[0,0]>=0.5

    def run(self,left,right,box):
        sy,sx=box
        # Copy only the common sprite area back. Padding remains on the GPU.
        height,width=sy.stop-sy.start,sx.stop-sx.start
        with torch.cuda.stream(self.stream):
            for k,(guide,codes) in enumerate((left,right)):
                self.host[k].numpy()[:]=codes
                self.host_guide[k].numpy()[:]=guide
                self.keys[k].copy_(self.host[k],non_blocking=True)
                self.guide[k].copy_(self.host_guide[k],non_blocking=True)
            self.graph.replay()
            t=self.host_targets[:,:height,:width]; g=self.host_indices[:,:height,:width]
            m=self.host_mask[:height,:width]
            t.copy_(self.targets[:,sy,sx],non_blocking=True)
            g.copy_(self.guides[:,sy,sx],non_blocking=True)
            m.copy_(self.prefer_left[sy,sx],non_blocking=True)
        self.stream.synchronize()
        return t.numpy().copy(),g.numpy().copy(),m.numpy().copy()


def source(catalog,record):
    path=catalog.parent / Path(record["registry"]).name
    raw=path.read_bytes()
    assert recipe.file_info(raw)==(record["sha256"],record["crc32"],record["registry_bytes"]),path.name
    meta,planes=recipe.compact.expand_metadata(raw)
    ref,sha,desc,cycles=inventory.unpack(meta)
    frames=[]; pos=0
    for desc_row in desc:
        w,h=desc_row[:2]
        stored=[]
        for size_at,codec_at in ((8,5),(266,267)):
            n,code=desc_row[size_at],desc_row[codec_at]
            assert code in (0,2)
            part=planes[pos:pos+n]
            pos+=n
            stored.append(zlib.decompress(part) if code==2 else part)
        I=np.frombuffer(stored[0],dtype=np.uint8).reshape((2*h,2*w))
        F=np.frombuffer(stored[1],dtype=np.uint8).reshape(I.shape) if stored[1] else np.zeros_like(I)
        key=hashlib.sha256(struct.pack("<HHhhB",*desc_row[:5])+I.tobytes()+F.tobytes()).digest()
        visible=bool(np.any(I>=2)) and not ((w,h)==(1,1) and np.all(I==2))
        frames.append((desc_row[:5],I,F,key,visible))
    assert pos==len(planes)
    return ref,sha,frames,cycles,desc,planes


def pair_geometry(a,b):
    l,t,r,d=inventory.bounds(a)
    ll,tt,rr,dd=inventory.bounds(b)
    x0,y0,x1,y1=min(l,ll),min(t,tt),max(r,rr),max(d,dd)
    size=max(inventory.extent(a,b))
    ox=((size-(x1-x0))//2-x0)//2*2
    oy=((size-(y1-y0))//2-y0)//2*2
    box=(slice(y0+oy-4,y1+oy+4),slice(x0+ox-4,x1+ox+4))
    return size,ox,oy,box


def make_canvas(frame,d,ox,oy):
    (_,_,x,y,_),I,F,_,_=frame
    key=np.zeros((d,d),np.int16)
    guide=np.zeros((d,d),np.uint8)
    px,py=ox-2*x,oy-2*y
    h,w=I.shape
    guide[py:py+h,px:px+w]=I
    key[py:py+h,px:px+w]=I.astype(np.int16)*8+F
    nearest=ndimage.distance_transform_edt(guide==0,return_distances=False,return_indices=True)
    return guide,key[nearest[0],nearest[1]]


def finish(fit,rgb_lut,frame,a,b,region,mid):
    targets,warped,prefer=mid
    l,lc=a
    r,rc=b
    body=(recipe.sdf(l>=2)+recipe.sdf(r>=2))<0
    # Keep the native phase on transitions where SDF loses the complete layer.
    if not body.any():
        return None
    wl,wr=warped
    guide=np.where((wl>=2)&(prefer|(wr<2)),wl,wr)
    valid=guide>=2
    if (body&~valid).any():
        if not valid.any():
            return None
        nearest=ndimage.distance_transform_edt(~valid,return_distances=False,return_indices=True)
        bad=body&~valid
        guide[bad]=guide[nearest[0],nearest[1]][bad]
    if np.any((l==1)|(r==1)):
        opaque=(l>0)|(r>0)
        midlab=recipe.to_oklab(targets[0,opaque]*255)
        left_error=np.linalg.norm(midlab-recipe.to_oklab(rgb_lut[lc[opaque],0]),axis=-1).mean()
        right_error=np.linalg.norm(midlab-recipe.to_oklab(rgb_lut[rc[opaque],0]),axis=-1).mean()
        shadow=(r if right_error<left_error else l)==1
        guide=np.where(body,guide,shadow.astype(np.uint8))
    else:
        guide=np.where(body,guide,0).astype(np.uint8)
    cropped=guide[region]
    if not np.any(cropped>=2):
        return None
    I,F,dep=fit.encode(cropped,targets[:,region[0],region[1]])
    return I,F,dep,recipe.representatives(I,*frame[0][:2])


def write_shard(ref,sha,frames,cycles,desc,planes,computed,inter,profile):
    meta=bytearray(struct.pack("<8s6I",REG.XN_REGISTRY_MAGIC,7,2,1,0xffff,profile.id,3))
    meta+=struct.pack("<8s32sII",ref.encode().ljust(8,b"\0"),bytes.fromhex(sha),len(frames)+len(computed),2*len(cycles)+1)
    meta+=profile.metadata()
    for old in desc:
        meta+=v6.FRAME.pack(*old)
    extra=bytearray()
    for (w,h,x,y,tr),(i,f,dep,reps) in computed:
        flags=int(bool(f.any()))
        encoded=[]
        codes=[]
        for plain in (i.tobytes(),f.tobytes() if flags else b""):
            packed=zlib.compress(plain,6) if plain else plain
            use=len(packed)<len(plain)
            encoded.append(packed if use else plain)
            codes.append(2 if use else 0)
        meta+=v6.FRAME.pack(w,h,x,y,tr,codes[0],flags,0,len(encoded[0]),*reps,dep.tobytes(),len(encoded[1]),codes[1])
        extra+=encoded[0]+encoded[1]
    for cy in [*cycles,*inter,[NONE,recipe.MARKER,len(cycles)]]:
        meta+=struct.pack(f"<I{len(cy)}I",len(cy),*cy)
    z=zlib.compress(meta,6)
    blob=struct.pack("<8s4I",recipe.compact.MAGIC,10,2,len(z),len(meta))+z+planes+extra
    hs,crc,n=recipe.file_info(blob)
    path=ROOT/"shards"/REG.catalog_shard_filename(hs)
    if not path.exists():
        temp=path.with_suffix(".tmp")
        temp.write_bytes(blob)
        temp.replace(path)
    # Native descriptors and compressed planes are preserved byte-for-byte.
    assert meta[80+len(profile.metadata()):80+len(profile.metadata())+len(desc)*v6.FRAME_BYTES]==b"".join(v6.FRAME.pack(*f) for f in desc)
    return dict(sha256=hs,crc32=crc,bytes=n,registry=path.name,frames=len(frames)+len(computed),
                index_bytes=sum(f[1].size for f in frames)+sum(f[1][0].size for f in computed))


class Producer:
    def __init__(self):
        self.catalog,self.parent=inventory.published()
        self.authority=json.loads(inventory.AUTHORITY.read_bytes())["resources"]
        self.plan=json.loads((ROOT/"target-plan.json").read_bytes())
        self.db,self.palette_rows,fitting,self.colors,partners=palette_data()
        self.fit=Fit(fitting)
        self.palette_gpu=torch.from_numpy(self.colors).to(device="cuda",dtype=torch.float32).div_(255)
        self.engines={}
        self.profile_template=(fitting,partners)
        self.results={}
        self.cache=collections.OrderedDict()
        self.pool=concurrent.futures.ThreadPoolExecutor(max_workers=8)
        (ROOT/"per-shard").mkdir(exist_ok=True)
        (ROOT/"shards").mkdir(exist_ok=True)

    def engine(self,d):
        assert d in (128,192,256,384),d
        if d not in self.engines:
            self.engines[d]=Motion(d,self.palette_gpu)
        return self.engines[d]

    def produce_ref(self,ref):
        start=time.perf_counter()
        resource=self.authority[ref]
        name,source_sha,frames,cycles,desc,planes=source(self.catalog,resource)
        assert name==ref and source_sha==self.plan[ref]["source_sha256"]
        fitting,partners=self.profile_template
        row=self.db.execute("SELECT DISTINCT palette_bgra FROM resources WHERE resref=? AND canonical_sha256=?",
                            (ref,source_sha)).fetchone()
        # For a range profile the renderer takes the live Character palette.
        assert row is not None, (ref, source_sha)
        profile=Profile(1,np.frombuffer(row[0],np.uint8),fitting,partners)
        table=[[NONE]*len(c) for c in cycles]
        pairs={}
        skip=collections.Counter()
        for c,cy in enumerate(cycles):
            if len(cy)<2:
                continue
            closes=inventory.closure(ref,c)
            for k,(i,j) in enumerate(zip(cy,cy[1:]+cy[:1] if closes else cy[1:])):
                l,r=frames[i],frames[j]
                if not l[-1] or not r[-1]:
                    skip["empty_or_placeholder"]+=1
                elif l[3]==r[3]:
                    skip["identical"]+=1
                else:
                    key=(l[3],r[3])
                    entry=pairs.setdefault(key,(i,j,[]))
                    entry[2].append((c,k))
        current=[]
        counts=collections.Counter()
        pixel_cost=0
        @functools.lru_cache(maxsize=128)
        def canvas(i,d,x,y):
            return make_canvas(frames[i],d,x,y)
        for key,(i,j,slots) in pairs.items():
            if key in self.cache:
                self.cache.move_to_end(key)
                current.append((key,i,slots,None))
                counts["shared_gpu_pairs"]+=1
                continue
            l,r=frames[i],frames[j]
            size,ox,oy,box=pair_geometry(l[0],r[0])
            if size==320:
                size=384
                ox+=32
                oy+=32
                box=tuple(slice(s.start+32,s.stop+32) for s in box)
            a,b=canvas(i,size,ox,oy),canvas(j,size,ox,oy)
            sy,sx=box
            mid=self.engine(size).run(a,b,box)
            w,h,x,y,_=l[0]
            px,py=ox-2*x-sx.start,oy-2*y-sy.start
            region=(slice(py,py+2*h),slice(px,px+2*w))
            task=self.pool.submit(finish,self.fit,self.colors,l,
                                  (a[0][sy,sx],a[1][sy,sx]),(b[0][sy,sx],b[1][sy,sx]),region,mid)
            current.append((key,i,slots,task))
            counts["gpu_pairs"]+=1
            pixel_cost+=size*size
        computed=[]
        for key,i,slots,task in current:
            if task is None:
                encoded=self.cache[key]
            else:
                encoded=task.result()
                self.cache[key]=encoded
            if encoded is None:
                skip["unsafe_silhouette"]+=len(slots)
                continue
            mid=len(frames)+len(computed)
            computed.append((frames[i][0],encoded))
            for c,k in slots:
                table[c][k]=mid
        while len(self.cache)>16000:
            self.cache.popitem(last=False)
        output=write_shard(ref,source_sha,frames,cycles,desc,planes,computed,table,profile) if computed else None
        oracle=ROOT/"per-shard"/f"{ref}.oracle"
        if output:
            with oracle.open("w",encoding="ascii",newline="\n") as f:
                for c,seq in enumerate(cycles):
                    for k,native in enumerate(seq):
                        m=table[c][k]
                        f.write(f"6110 {ref} {c} {k} {native} {m if m!=NONE else -1}\n")
        return dict(ref=ref,source_sha256=source_sha,native_shard=resource["sha256"],native_frames=len(frames),
                    frames_added=len(computed),native_slots=sum(map(len,cycles)),
                    interpolated_slots=sum(len(slots) for _,_,slots,_ in current)-skip["unsafe_silhouette"],
                    pair_pixels=pixel_cost,**counts,**skip,seconds=round(time.perf_counter()-start,4),output=output)

    def run(self):
        start=time.perf_counter()
        accumulator=ROOT/"timing-attempts.jsonl"
        order=sorted(self.plan,key=lambda s:(not s.startswith("C"),s))
        count=0
        try:
            for n,ref in enumerate(order,1):
                if ref==inventory.WALK:
                    continue
                report=ROOT/"per-shard"/f"{ref}.json"
                if report.exists():
                    continue
                row=self.produce_ref(ref)
                atomic_json(report,row)
                count+=1
                if count%10==0 or n==len(order):
                    print(f"{n}/{len(order)} · {ref} · {time.perf_counter()-start:.1f} s",flush=True)
        finally:
            with accumulator.open("a",encoding="utf-8") as f:
                f.write(json.dumps(dict(completed=count,seconds=round(time.perf_counter()-start,3)))+"\n")
            self.pool.shutdown()


if __name__=="__main__":
    Producer().run()
