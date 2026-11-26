"""Replay possible interior camera destinations against one measured residency snapshot."""
import json
from math import floor
from pathlib import Path
import struct
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"map-opening-vanilla-20261126-v1"))
from terrain import base_cells, bg2lib

root=Path(bg2lib.GAME_DIR)/"override"
wed=(root/"AR1000.WED").read_bytes()
tis=(root/"AR1000.TIS").read_bytes()
w,h,cells=base_cells(wed)
count,stride,offset,side=struct.unpack_from("<4I",tis,8)
assert (w,h,stride,side)==(80,60,12,256)
tile_pages=list(struct.iter_unpack("<iii",tis[offset:]))
pages=[{tile_pages[i][0] for i in (*primary,secondary) if i>=0}-{-1} for primary,secondary,*_ in cells]
log=Path(sys.argv[1])
trace=json.loads(log.read_text())
missing={int(name[5:]) for name in trace["Missing1"].split()}
assert len(missing)+int(trace["ExitStart1"])==101
selected=json.loads(Path(sys.argv[2]).read_text())["Selected"].split()
half_w,half_h=map(float,selected[2:])
hist={}
for y in range(32,h*64,64):
    for x in range(32,w*64,64):
        if x-half_w<0 or x+half_w>=w*64 or y-half_h<0 or y+half_h>=h*64:
            continue
        needed=set()
        for row in range(floor((y-half_h)/64),floor((y+half_h)/64)+1):
            for col in range(floor((x-half_w)/64),floor((x+half_w)/64)+1):
                needed.update(pages[row*w+col])
        n=len(needed & missing)
        hist[n]=hist.get(n,0)+1
print(json.dumps(dict(snapshot=log.name, half_extent=[half_w,half_h], positions=sum(hist.values()),
                      missing_histogram=dict(sorted(hist.items()))),indent=2))
