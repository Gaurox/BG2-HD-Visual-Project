import json, collections, statistics as st
rows=json.load(open('rows.json'))
same=[r for r in rows if r['kind']=='slot' and r['created']=='false' and r['sequence']==r['previousSequence']]
fast=[r for r in same if float(r['dtMs'])<50]
print('fast by (resref,seq):',collections.Counter((r['resref'],r['sequence']) for r in fast).most_common(8))
print('fast slot pairs:',collections.Counter((r['previousSlot'],r['slot']) for r in fast).most_common(8))
slow=[r for r in same if 90<float(r['dtMs'])<200]
print('slow by (resref,seq):',collections.Counter((r['resref'][:4],r['sequence']) for r in slow).most_common(8))
print('slow slot pairs:',collections.Counter((r['previousSlot'],r['slot']) for r in slow).most_common(8))
pos=[r for r in rows if r['kind']=='pos' and r['world']=='1']
d=[float(r['dtMs']) for r in pos if float(r['dtMs'])<500]
print('pos n',len(pos),'dt hist', sorted(collections.Counter(round(x/5)*5 for x in d).items())[:15])
print('pos step', collections.Counter((int(r['dx']),int(r['dy'])) for r in pos).most_common(12))
# speed per actor runs
acts=collections.defaultdict(list)
for r in pos: acts[r['actor']].append(r)
for a,v in list(acts.items())[:8]:
    dd=[float(r['dtMs']) for r in v if float(r['dtMs'])<500]
    step=[ (int(r['dx'])**2+int(r['dy'])**2)**.5 for r in v if float(r['dtMs'])<500]
    if dd: print(a,len(v),'dt med',round(st.median(dd),1),'step med',round(st.median(step),2))
# walk slots: position change per native slot (seq 10 walking?) for slot rows during move
walk=[r for r in same if (int(r['dx']),int(r['dy']))!=(0,0)]
print('slot changes with movement', len(walk), collections.Counter((r['resref'][:4],r['sequence']) for r in walk).most_common(6))
print('move per slot', collections.Counter((int(r['dx']),int(r['dy'])) for r in walk).most_common(10))
