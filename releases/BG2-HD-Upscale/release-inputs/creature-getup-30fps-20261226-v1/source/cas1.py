"""SetSequence, cas sequence 1 (releve/awake) : cycle reellement choisi par chaque classe (table de sauts suivie, base ajoutee a la direction)"""
import sys,struct; sys.argv=['x','BaldurReal.exe']; sys.path.insert(0,'.work/releve-complet-20261226-v1'); import desas as d
N={}
for l in open(d.G/'EEex/loader/v2.7.3.0/bg2ee/function_names.db',encoding='utf-8',errors='replace'):
    p=l.rstrip('\n').split('\t')
    if len(p)>1: N[p[1]]=int(p[0],16)
A=sorted(set(N.values()))
for c in('Ambient','AmbientStatic','CharacterOld','Monster','MonsterAnkheg','MonsterLarge','MonsterLarge16','MonsterLayered','MonsterLayeredSpell','MonsterMulti','MonsterMultiNew','MonsterOld','MonsterQuadrant','TownStatic'):
    v=N.get(f'CGameAnimationType{c}::SetSequence'); 
    if not v: print(c,'absent'); continue
    I=d.dis(v,60); T=None
    for i in I:
        if i.mnemonic=='mov' and '*4 + 0x' in i.op_str: T=0x140000000+int(i.op_str.split('*4 + ')[1].rstrip(']'),16); break
    M=None
    for i in I:
        if i.mnemonic=='movzx' and '+ 0x' in i.op_str and '*' not in i.op_str and int(i.op_str.split('+ ')[-1].rstrip(']'),16)>0x100000: M=0x140000000+int(i.op_str.split('+ ')[-1].rstrip(']'),16)
    if not T: print(c,hex(v),'pas de table'); [print('  ',i.mnemonic,i.op_str) for i in I[:40]]; continue
    print('==',c,'|',' ; '.join(i.mnemonic+' '+i.op_str for i in I if i.mnemonic in('cmp','ja','movsx','movzx','lea','dec','sub','movsxd') or '*4' in i.op_str)[:90])
    dc=any(i.mnemonic=='dec' or (i.mnemonic in('sub','lea') and (i.op_str.endswith(', 1') or i.op_str.endswith('- 1]'))) for i in I[:next(n for n,i in enumerate(I) if '*4 + 0x' in i.op_str)]); print('  decalage',int(dc))
    for k in(1,5,9,16):
        k-=dc; z=d.b[d.off(M)+k] if M else k; t=0x140000000+struct.unpack_from('<I',d.b,d.off(T)+4*z)[0]; o=[]
        for i in d.dis(t,45):
            if i.mnemonic in('mov','lea','cmp','jne','je','jmp') : o.append(i.mnemonic+' '+i.op_str.replace('qword ptr ','').replace('word ptr ','').replace('dword ptr ',''))
            if i.mnemonic=='jmp': break
        print('  seq',k+dc,hex(t),' ; '.join(o)[:430])
