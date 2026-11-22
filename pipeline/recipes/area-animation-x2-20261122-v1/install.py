"""Installe / restaure en jeu le pack d'animations de zones en x2 reel (registre v4) et le DLL candidat.

  python -B install.py install | restore | status        (jeu et InfinityLoader fermes)

install : sauvegarde (iee-qa-backups/optim-area-registry-v4-20261122-v1/) du DLL courant, des 234 registres loose et de l'ancienne
          archive AreaAnimations-X4.zip (deplacee, pas copiee) ; puis copie la nouvelle archive et les 234 index, remplace les registres
          par leur version v4 et installe le DLL candidat. Etat de depart attendu : x2 simule (aucun <ZONE>.index present).
restore : retire nouvelle archive et index, remet l'ancienne archive, les registres v3 et le DLL sauvegarde, SHA verifies.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUN = HERE / 'run'
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from workspace_paths import get_path  # noqa: E402

GAME = Path(get_path('bg2ee_game_root'))
ASSETS = GAME / 'iee-assets'
PACKDIR = ASSETS / 'area-animation-pack'
AREAS = ASSETS / 'areas'
DLL = GAME / 'InfinityEngine-Enhancer.dll'
CAND = ROOT / 'engine/InfinityEngine-Enhancer/source-patchee/build-effects-linear-20261122-v1/Release/InfinityEngine-Enhancer.dll'
BK = GAME / 'iee-qa-backups/optim-area-registry-v4-20261122-v1'
RECEIPT = BK / 'receipt.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def closed():
    out = subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower()
    return not any(name in out for name in ('baldur', 'infinityloader'))


def atomic_copy(src, dst):
    tmp = Path(str(dst) + '.v4tmp')
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def install():
    assert closed(), 'Quitter BG2EE et InfinityLoader'
    assert not BK.exists(), 'sauvegarde deja presente'
    zones = sorted(p.stem for p in (RUN / 'area-animation-pack').glob('*.index'))
    manifest = json.loads((RUN / 'manifest.json').read_text())
    assert len(zones) == manifest['zones'] == 234, 'pack incomplet'
    assert CAND.exists(), 'DLL candidat absent'
    assert (PACKDIR / 'AreaAnimations-X4.zip').exists(), 'ancienne archive absente'
    present = [z for z in zones if (PACKDIR / f'{z}.index').exists()]
    assert not present, f'index deja presents (etat x2 simule attendu) : {present[:3]}'
    free = shutil.disk_usage(GAME).free
    assert free > 8 * 2 ** 30, 'espace libre insuffisant'
    (BK / 'registries').mkdir(parents=True)
    (BK / 'dll').mkdir()
    receipt = {'dll_before': sha(DLL), 'dll_after': sha(CAND), 'zip_new': manifest['zip_sha256'].upper(), 'zones': {}}
    shutil.copy2(DLL, BK / 'dll' / DLL.name)
    for z in zones:
        reg = AREAS / z / 'AreaAnimations-X4.registry'
        shutil.copy2(reg, BK / 'registries' / f'{z}.registry')
        receipt['zones'][z] = {'registry_before': sha(reg), 'registry_after': sha(RUN / 'areas' / z / 'AreaAnimations-X4.registry')}
    old_zip = PACKDIR / 'AreaAnimations-X4.zip'
    receipt['zip_old'] = sha(old_zip)
    RECEIPT.write_text(json.dumps(receipt, indent=0))
    os.replace(old_zip, BK / 'AreaAnimations-X4.zip')          # deplacement instantane (meme volume)
    atomic_copy(RUN / 'area-animation-pack' / 'AreaAnimations-X4.zip', PACKDIR / 'AreaAnimations-X4.zip')
    assert sha(PACKDIR / 'AreaAnimations-X4.zip') == receipt['zip_new'], 'archive copiee differente'
    for z in zones:
        atomic_copy(RUN / 'areas' / z / 'AreaAnimations-X4.registry', AREAS / z / 'AreaAnimations-X4.registry')
        atomic_copy(RUN / 'area-animation-pack' / f'{z}.index', PACKDIR / f'{z}.index')
    atomic_copy(CAND, DLL)
    assert sha(DLL) == receipt['dll_after']
    print('INSTALLE :', len(zones), 'zones (registre v4, x2 reel), archive', manifest['zip_bytes'], 'octets, DLL', receipt['dll_after'][:12])


def restore():
    assert closed(), 'Quitter BG2EE et InfinityLoader'
    receipt = json.loads(RECEIPT.read_text())
    for z, v in receipt['zones'].items():
        index = PACKDIR / f'{z}.index'
        if index.exists():
            index.unlink()
        atomic_copy(BK / 'registries' / f'{z}.registry', AREAS / z / 'AreaAnimations-X4.registry')
        assert sha(AREAS / z / 'AreaAnimations-X4.registry') == v['registry_before'], z
    zip_path = PACKDIR / 'AreaAnimations-X4.zip'
    if (BK / 'AreaAnimations-X4.zip').exists():
        if zip_path.exists():
            zip_path.unlink()
        os.replace(BK / 'AreaAnimations-X4.zip', zip_path)
    assert sha(zip_path) == receipt['zip_old'], 'ancienne archive differente'
    atomic_copy(BK / 'dll' / DLL.name, DLL)
    assert sha(DLL) == receipt['dll_before']
    print('RESTAURE : registres v3, ancienne archive, DLL precedent ; index retires (etat x2 simule)')


def status():
    receipt = json.loads(RECEIPT.read_text())
    idx = sum((PACKDIR / f'{z}.index').exists() for z in receipt['zones'])
    reg4 = sum(sha(AREAS / z / 'AreaAnimations-X4.registry') == v['registry_after'] for z, v in receipt['zones'].items())
    print('index presents', idx, '/', len(receipt['zones']), '| registres v4', reg4,
          '| DLL', 'candidat' if sha(DLL) == receipt['dll_after'] else 'autre',
          '| archive', 'x2' if sha(PACKDIR / 'AreaAnimations-X4.zip') == receipt['zip_new'] else 'autre')


if __name__ == '__main__':
    {'install': install, 'restore': restore, 'status': status}[sys.argv[1]]()
