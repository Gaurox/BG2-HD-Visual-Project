import json, collections, statistics as st
rows=json.load(open('rows.json'))
slot=[r for r in rows if r['kind']=='slot' and r['created']=='false' and r['world']=='1']
same=[r for r in slot if r['sequence']==r['previousSequence']]
print('slot changes', len(slot), 'same-seq', len(same))
dts=[float(r['dtMs']) for r in same]
fr=[int(r['frames']) for r in same]
def hist(v, w):
    c=collections.Counter(round(x/w)*w for x in v); return sorted(c.items())[:25]
print('dt hist (5ms):', hist(dts,5))
print('frames hist:', sorted(collections.Counter(fr).items()))
print('median dt', st.median(dts), 'mean', st.mean(dts))
# per frame duration
per=[float(r['dtMs'])/int(r['frames']) for r in same if int(r['frames'])>0]
print('ms per presented frame median', st.median(per))
# per sequence
by=collections.defaultdict(list)
for r in same: by[(r['owner'][21:],r['animation'],r['sequence'])].append(float(r['dtMs']))
for k,v in sorted(by.items(), key=lambda kv:-len(kv[1]))[:20]:
    print(k, len(v), 'median', round(st.median(v),1), 'p10', round(sorted(v)[len(v)//10],1), 'p90', round(sorted(v)[len(v)*9//10],1))
# step size
steps=collections.Counter((int(r['slot'])-int(r['previousSlot'])) for r in same)
print('slot step', steps.most_common(8))
anims=collections.Counter((r['owner'][21:],r['animation'],r['resref'][:4]) for r in rows if r['kind']=='slot')
print(anims.most_common(20))
print('paused rows', sum(1 for r in rows if r['world']=='0'))
