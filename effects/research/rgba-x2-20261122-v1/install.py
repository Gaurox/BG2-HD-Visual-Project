"""Installe / restaure en jeu le pack d'effets en x2 par ressource (registre v4) et le DLL candidat.

  python -B install.py {install,restore,status} [--revision {v1,v2}]  (jeu et InfinityLoader fermes)

install : deplace les fichiers courants de iee-assets/effects vers la sauvegarde de la revision,
          sauvegarde le DLL courant, copie les 7 fichiers du pack et installe le DLL candidat.
restore : remet les fichiers d'origine (SHA verifies), retire les fichiers du pack x2, remet le DLL sauvegarde.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FINAL = HERE / 'run/final'
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from workspace_paths import get_path  # noqa: E402

GAME = Path(get_path('bg2ee_game_root'))
EFFECTS = GAME / 'iee-assets/effects'
DLL = GAME / 'InfinityEngine-Enhancer.dll'
ENGINE = ROOT / 'engine/InfinityEngine-Enhancer/source-patchee'
CAND = ENGINE / 'build-effects-linear-20261122-v1/Release' / DLL.name
BK = GAME / 'iee-qa-backups/optim-effects-x2-20261122-v1'
RECEIPT = BK / 'receipt.json'
PACK_FILES = ('EffectAnimations-X4.registry', 'EffectStorage-X4.index', 'EffectCrops-X4.index', 'EffectTiles-X4.index',
              'EffectSharedTiles-X4.index', 'EffectSharedTiles-X4.bin', 'EffectSharedTiles-X4.dictionary.rgba')


def sha(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        while chunk := stream.read(8 * 1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest().upper()


def closed():
    out = subprocess.run(['tasklist'], capture_output=True, text=True, check=True).stdout.lower()
    return not any(name in out for name in ('baldur', 'infinityloader'))


def atomic_copy(src, dst):
    tmp = Path(str(dst) + '.x2tmp')
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def install():
    assert closed(), 'Quitter BG2EE et InfinityLoader'
    assert not BK.exists(), 'sauvegarde deja presente'
    assert all((FINAL / n).exists() for n in PACK_FILES), 'pack final incomplet'
    assert CAND.exists(), 'DLL candidat absent'
    assert shutil.disk_usage(GAME).free > 10 * 2 ** 30, 'espace libre insuffisant'
    old = BK / 'old-effects'
    old.mkdir(parents=True)
    (BK / 'dll').mkdir()
    receipt = {'old': {}, 'new': {n: sha(FINAL / n) for n in PACK_FILES}, 'dll_before': sha(DLL), 'dll_after': sha(CAND)}
    shutil.copy2(DLL, BK / 'dll' / DLL.name)
    names = sorted(p.name for p in EFFECTS.iterdir() if p.is_file())
    for n in names:
        receipt['old'][n] = sha(EFFECTS / n)
    RECEIPT.write_text(json.dumps(receipt, indent=0))
    moved, installed = [], []
    dll_replaced = False
    try:
        for n in names:
            os.replace(EFFECTS / n, old / n)  # Meme volume.
            moved.append(n)
        for n in PACK_FILES:
            atomic_copy(FINAL / n, EFFECTS / n)
            installed.append(n)
            assert sha(EFFECTS / n) == receipt['new'][n], n
        atomic_copy(CAND, DLL)
        dll_replaced = True
        assert sha(DLL) == receipt['dll_after']
    except Exception:
        for n in installed:
            (EFFECTS / n).unlink()
        for n in moved:
            os.replace(old / n, EFFECTS / n)
        if dll_replaced:
            atomic_copy(BK / 'dll' / DLL.name, DLL)
        raise
    print('INSTALLE : pack effets x2 (', len(PACK_FILES), 'fichiers ), DLL', receipt['dll_after'][:12], '; anciens fichiers :', len(names))


def restore():
    assert closed(), 'Quitter BG2EE et InfinityLoader'
    receipt = json.loads(RECEIPT.read_text())
    assert all((BK / 'old-effects' / n).is_file() for n in receipt['old']), 'sauvegarde des effets incomplete ou deja restauree'
    assert sha(BK / 'dll' / DLL.name) == receipt['dll_before'], 'DLL sauvegarde invalide'
    for n in PACK_FILES:
        p = EFFECTS / n
        if p.exists():
            p.unlink()
    for n, digest in receipt['old'].items():
        os.replace(BK / 'old-effects' / n, EFFECTS / n)
        assert sha(EFFECTS / n) == digest, n
    atomic_copy(BK / 'dll' / DLL.name, DLL)
    assert sha(DLL) == receipt['dll_before']
    print('RESTAURE : fichiers d\'effets et DLL d\'origine, SHA verifies')


def status():
    receipt = json.loads(RECEIPT.read_text())
    now = {n: (EFFECTS / n).exists() and sha(EFFECTS / n) == d for n, d in receipt['new'].items()}
    print('pack x2 present', sum(now.values()), '/', len(now), '| DLL', 'candidat' if sha(DLL) == receipt['dll_after'] else 'autre')


if __name__ == '__main__':
    actions = {'install': install, 'restore': restore, 'status': status}
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=actions)
    parser.add_argument('--revision', choices=('v1', 'v2'), default='v1')
    args = parser.parse_args()
    if args.revision == 'v2':
        FINAL = HERE / 'run/v2/final'
        CAND = ENGINE / 'build-effects-x2-20261122-v2/Release' / DLL.name
        BK = BK.with_name('optim-effects-x2-20261122-v2')
        RECEIPT = BK / 'receipt.json'
    actions[args.action]()
