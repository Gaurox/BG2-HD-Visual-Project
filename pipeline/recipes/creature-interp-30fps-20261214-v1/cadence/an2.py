import json, collections, statistics as st
rows=json.load(open('rows.json'))
def sec(r): h,m,s=r['ts'].split(' ')[1].split(':'); return int(m)*60+float(s)
t0=sec(rows[0])
same=[r for r in rows if r['kind']=='slot' and r['created']=='false' and r['sequence']==r['previousSequence']]
win=collections.defaultdict(list)
for r in same: win[int((sec(r)-t0)//3)].append(r)
for w in sorted(win):
    v=win[w]; d=[float(r['dtMs']) for r in v]; per=[float(r['dtMs'])/int(r['frames']) for r in v if int(r['frames'])>0]
    fast=sum(1 for x in d if x<50); slow=sum(1 for x in d if x>90)
    seqs=collections.Counter((r['resref'][:4],r['sequence']) for r in v).most_common(4)
    print(f"{w*3:3d}s n={len(v):3d} med={st.median(d):5.1f} msPerFrame={st.median(per):5.1f} fast={fast:3d} slow={slow:3d} {seqs}")
