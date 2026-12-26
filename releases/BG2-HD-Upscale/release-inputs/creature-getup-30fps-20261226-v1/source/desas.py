import sys,struct,re
sys.path.insert(0,'G:/AI/BG2_Upscale/sprite/.work/q3m-runtime-tools-20261003-v1')
import capstone
from pathlib import Path
G=Path('G:/AI/BG2_Upscale/backups/compat-tests/r3-mods/R10/game'); b=(G/sys.argv[1]).read_bytes(); pe=struct.unpack_from('<I',b,0x3c)[0]; n=struct.unpack_from('<H',b,pe+6)[0]; o=struct.unpack_from('<H',b,pe+20)[0]; base=struct.unpack_from('<Q',b,pe+24+24)[0]; S=[struct.unpack_from('<8sIIII',b,pe+24+o+40*i) for i in range(n)]
def off(v):
    r=v-base
    for nm,vs,va,rs,ro in S:
        if va<=r<va+max(vs,rs): return ro+r-va
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
def dis(v,k=60):
    out=[]
    for i in md.disasm(b[off(v):off(v)+k*8],v):
        out.append(i); 
        if i.mnemonic=='ret' or i.mnemonic=='int3' or len(out)>=k: break
    return out
if __name__=='__main__':
    print([(s[0].rstrip(b'\0'),hex(s[2]),hex(s[1])) for s in S][:4],hex(base))
    for a in sys.argv[2:]: print('==',a); [print(hex(i.address),i.mnemonic,i.op_str) for i in dis(int(a,16),45)]
