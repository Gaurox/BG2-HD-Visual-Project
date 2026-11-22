"""AR3000: RDO-lite (T=16) on the 42 map pages only (no animation change). Usage: install|restore|status (game closed)."""
import json,shutil,sys
from pathlib import Path
sys.path.insert(0,'G:/AI/BG2_Upscale/docs/measurements/installer-size-20261122-v1/water-test'); sys.path.insert(0,'G:/AI/BG2_Upscale/docs/measurements/installer-size-20261122-v1')
from ar3000_full_test import rdo_page,sha,closed,OVR,GAME,THR
BK=GAME/'iee-qa-backups/optim-test-ar3000-rdo-pages-20261122-v1'; RECEIPT=BK/'receipt.json'
ORIG=GAME/'iee-qa-backups/optim-test-ar3000-full-20261122-v1/pages'
PAGES=[f'A3000{i:02d}.PVRZ' for i in range(42)]
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'; assert not BK.exists()
    for n in PAGES: assert sha(OVR/n)==sha(ORIG/n),f'{n} pas a l etat d origine'
    BK.mkdir(parents=True); rec={'threshold':THR,'pages':{}}; t0=t1=0
    for n in PAGES: shutil.copy2(OVR/n,BK/n)
    for n in PAGES:
        p=OVR/n; b=p.read_bytes(); nb,ps=rdo_page(b,THR); p.write_bytes(nb)
        rec['pages'][n]={'orig':sha(BK/n),'new':sha(p),'psnr':ps}; t0+=len(b); t1+=len(nb)
    rec['bytes']=[t0,t1]; RECEIPT.write_text(json.dumps(rec,indent=1)); print('installed',len(PAGES),'pages',t0,'->',t1)
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'; rec=json.loads(RECEIPT.read_text())
    for n,h in rec['pages'].items(): shutil.copy2(BK/n,OVR/n); assert sha(OVR/n)==h['orig'],n
    print('restored',len(rec['pages']),'pages, SHA verifies')
def status():
    rec=json.loads(RECEIPT.read_text()) if RECEIPT.exists() else {'pages':{}}
    print('rdo state:',sum(sha(OVR/n)==v['new'] for n,v in rec['pages'].items()),'/',len(rec['pages']),'| original:',sum(sha(OVR/n)==v['orig'] for n,v in rec['pages'].items()))
if __name__=='__main__': {'install':install,'restore':restore,'status':status}[sys.argv[1]]()
