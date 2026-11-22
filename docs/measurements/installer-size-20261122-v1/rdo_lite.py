import json,zlib,struct,numpy as np,random,sys
R='G:/AI/BG2_Upscale/'
S="C:/Users/Adrien/AppData/Local/Temp/claude/3f4eb2858c173f48/1dc81642-0c16-4481-8e67-5e612f2a4b43/scratchpad/"
def c565(q):
    r=(q>>11)&31;g=(q>>5)&63;b=q&31
    return np.stack([(r*527+23)//64,(g*259+33)//64,(b*527+23)//64],-1).astype(np.float32)
def dec_color(blk):  # blk (N,8) uint8
    c0=blk[:,0].astype(np.uint32)|(blk[:,1].astype(np.uint32)<<8); c1=blk[:,2].astype(np.uint32)|(blk[:,3].astype(np.uint32)<<8)
    a=c565(c0);b=c565(c1)
    four=(c0>c1)[:,None]
    p2=np.where(four,(2*a+b)/3,(a+b)/2); p3=np.where(four,(a+2*b)/3,np.zeros_like(a))
    pal=np.stack([a,b,p2,p3],1)  # N,4,3
    bits=blk[:,4].astype(np.uint32)|(blk[:,5].astype(np.uint32)<<8)|(blk[:,6].astype(np.uint32)<<16)|(blk[:,7].astype(np.uint32)<<24)
    idx=np.stack([(bits>>(2*i))&3 for i in range(16)],1)
    return np.take_along_axis(pal,idx[:,:,None].repeat(3,2),1)  # N,16,3
def dec_alpha(blk):
    a0=blk[:,0].astype(np.float32);a1=blk[:,1].astype(np.float32)
    bits=np.zeros(len(blk),np.uint64)
    for k in range(6): bits|=blk[:,2+k].astype(np.uint64)<<np.uint64(8*k)
    idx=np.stack([((bits>>np.uint64(3*i))&np.uint64(7)).astype(np.int64) for i in range(16)],1)
    pal=np.zeros((len(blk),8),np.float32); pal[:,0]=a0;pal[:,1]=a1
    gt=(a0>a1)
    for i in range(1,7):
        pal[:,i+1]=np.where(gt,((7-i)*a0+i*a1)/7,0)
    for i in range(1,5):
        pal[:,i+1]=np.where(~gt,((5-i)*a0+i*a1)/5,pal[:,i+1])
    pal[:,6]=np.where(~gt,0,pal[:,6]); pal[:,7]=np.where(~gt,255,pal[:,7])
    return np.take_along_axis(pal,idx,1)[:,:,None]
def run(path,thrs):
    b=open(R+path,'rb').read()
    raw=zlib.decompress(b[4:]) if True else None
    pf=struct.unpack_from('<Q',raw,8)[0]; h,w=struct.unpack_from('<II',raw,24); meta=struct.unpack_from('<I',raw,48)[0]
    hdr=raw[:52+meta]; body=raw[52+meta:]
    bs=8 if pf==7 else 16
    nb=len(body)//bs; blk=np.frombuffer(body[:nb*bs],np.uint8).reshape(nb,bs).copy()
    def dec(x): 
        return dec_color(x[:,bs-8:]) if bs==8 else np.concatenate([dec_color(x[:,8:]),dec_alpha(x[:,:8])],2)
    D=dec(blk); wb=w//4
    base=len(zlib.compress(raw,9))+4
    out=[]
    for T in thrs:
        cur=blk.copy(); curD=D.copy(); rep=0
        # candidate list per block: left, up, up-left? use left, up, left2
        for off in (1,wb,2,wb+1):
            idxs=np.arange(off,nb)
            cand=cur[idxs-off]; candD=curD[idxs-off]
            e=((candD-curD[idxs])**2).mean((1,2))
            ok=(e<=T)&(~(cur[idxs]==cand).all(1))
            sel=idxs[ok]
            # avoid chains conflicting: apply, errors measured vs current (approx; accumulate vs original later)
            cur[sel]=cand[ok]; curD[sel]=candD[ok]; rep+=ok.sum()
        newbody=cur.tobytes()+body[nb*bs:]
        z=len(zlib.compress(hdr+newbody,9))+4
        mse=((curD-D)**2).mean(); psnr=10*np.log10(255**2/mse) if mse>0 else 99
        blkpsnr_worst=None
        out.append((T,rep/nb,z/base,psnr))
    return pf,w,base,out
if __name__=='__main__':
    r=json.load(open(S+'survey_bc.json')); random.seed(2)
    d1=[x for x in r if x['fmt']==7 and x['k']=='map' and '::' not in x['p']]; d5=[x for x in r if x['fmt']==11 and x['k']=='map' and '::' not in x['p'] and x['w']==2048]
    for grp,n in ((d1,5),(d5,4)):
        for x in random.sample(grp,n):
            pf,w,base,out=run(x['p'],[1,2,4,8,16])
            print(x['p'].split('/')[-1],'fmt',pf,w,'orig',base)
            for T,rep,ratio,ps in out: print(f'   T={T:2d} replaced {100*rep:5.1f}% size {100*ratio:5.1f}% (-{100-100*ratio:4.1f}%) PSNR vs orig {ps:5.1f} dB')
