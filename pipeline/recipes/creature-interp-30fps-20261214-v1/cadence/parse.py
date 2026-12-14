import re, sys, collections, statistics as st
ts_re=re.compile(r'^\[(\d+-\d+-\d+ \d+:\d+:(\d+\.\d+))\]')
kv=re.compile(r'(\w+)=([^,]+)')
rows=[]
for line in open('session.log',encoding='utf-8',errors='replace'):
    if 'CADENCE v1' not in line: continue
    kind='slot' if 'CADENCE v1 slot' in line else 'pos'
    d={k:v.strip() for k,v in kv.findall(line.split('CADENCE v1 ',1)[1].split(':',1)[1])}
    d['kind']=kind; d['ts']=ts_re.match(line).group(1); rows.append(d)
import json; json.dump(rows,open('rows.json','w'))
print(len(rows), rows[0]['ts'], rows[-1]['ts'])
