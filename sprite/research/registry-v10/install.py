"""Prepare, install, verify, or restore the three-family V10 dev experiment."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import zlib

from build import FAMILIES, ROOT, SOURCES
import run_creature_sprite_x2 as registry
from workspace_paths import get_path

GAME = Path(get_path('bg2ee_game_root'))
ASSETS = GAME / 'iee-assets/creature-sprites'
CATALOG = 'CreatureSprites-XN.catalog'
DLL = 'InfinityEngine-Enhancer.dll'
ENGINE = ROOT / 'engine/InfinityEngine-Enhancer/source-patchee'
SOURCE_DLL = ENGINE / 'build-sprite-registry-v10-20261122-v1/Release' / DLL
NEAREST_DLL = ENGINE / 'build-sprite-registry-v10-nearest-20261122-v1/Release' / DLL
PREVIOUS_DLL_SHA = '60982EB64A628F7D4AD52964D53557EBCB683DABFCFDC490FA5E6747790D1474'
RUN = ROOT / 'sprite/.work/registry-v10-20261122-v1'
STAGE = RUN / 'dev-install'
BACKUP = GAME / 'iee-qa-backups/optim-sprite-registry-v10-20261122-v1'


def sha(path):
    return registry.sha256_file(path).upper()


def check(path, expected):
    if not path.is_file() or sha(path) != expected:
        raise RuntimeError(f'Identité inattendue : {path}')


def closed():
    processes = subprocess.run(['tasklist'], capture_output=True, text=True, check=True).stdout.lower()
    if 'baldur' in processes or 'infinityloader' in processes:
        raise RuntimeError('Fermer BG2EE et InfinityLoader')


def patch_catalog(output):
    catalog = ASSETS / CATALOG
    raw = bytearray(catalog.read_bytes())
    before = hashlib.sha256(raw).hexdigest().upper()
    parent = registry.read_sealed_catalog_index(catalog, before)
    anims, comps, memberships = struct.unpack_from('<III', raw, 16)
    comp_offset = (registry.REGISTRY_CATALOG_HEADER_BYTES + anims * registry.REGISTRY_CATALOG_ANIMATION_ENTRY_BYTES
                   + memberships * registry.REGISTRY_CATALOG_MEMBERSHIP_BYTES)
    shard_offset = comp_offset + comps * registry.REGISTRY_CATALOG_COMPONENT_ENTRY_BYTES
    old_by_hash = {row['sha256']: row for row in parent['shards']}
    replacements = {}
    for family, (_, count) in FAMILIES.items():
        candidates = sorted((RUN / family).glob('*.v10'))
        if len(candidates) != count:
            raise RuntimeError(f'Lot incomplet : {family}')
        for candidate in candidates:
            old_path = SOURCES / candidate.with_suffix('.registry').name
            old_hash = old_path.stem.removeprefix('CreatureSprites-XN-')
            row = old_by_hash[old_hash]
            with old_path.open('rb') as stream:
                ref = stream.read(40)[32:].split(b'\0')[0].decode('ascii')
            if not ref.startswith(family) or row['resource_count'] != 1:
                raise RuntimeError(f'Feuille hors périmètre : {old_path}')
            replacements[row['index']] = (candidate, ref, Path(row['registry']).name, old_hash)

    selected = [row for row in parent['directory'] if any(row['resref'].startswith(family) for family in FAMILIES)]
    touched = {row['shard_index'] for row in selected}
    if touched != replacements.keys():
        raise RuntimeError('Le catalogue actif ne correspond pas au prototype')
    components = {}
    for route in parent['directory']:
        index = route['shard_index']
        if index not in touched:
            continue
        component = parent['components'][route['component_index']]
        if (route['resref'] != replacements[index][1] or route['resource_ordinal'] != 0
                or component['shard_count'] != 1 or component['shard_start'] != index):
            raise RuntimeError(f'Route hors périmètre : {route}')
        components[index] = component

    files = []
    delta = 0
    for index, (candidate, ref, old_name, old_hash) in replacements.items():
        old = parent['shards'][index]
        check(ASSETS / old_name, old_hash)
        data = candidate.read_bytes()
        new_hash = hashlib.sha256(data).hexdigest().upper()
        new_name = registry.catalog_shard_filename(new_hash)
        shard = registry.catalog_shard_entry_bytes(dict(old, sha256=new_hash, crc32=zlib.crc32(data),
                                                        registry_bytes=len(data)), candidate)
        at = shard_offset + index * registry.REGISTRY_CATALOG_SHARD_ENTRY_BYTES
        raw[at:at + len(shard)] = shard
        component = components[index]
        at = comp_offset + component['index'] * registry.REGISTRY_CATALOG_COMPONENT_ENTRY_BYTES
        digest = registry.catalog_component_digest(parent['scale'], [shard])
        raw[at:at + 32] = bytes.fromhex(digest)
        struct.pack_into('<Q', raw, at + 64, len(data))
        (output / new_name).write_bytes(data)
        delta += len(data) - old['registry_bytes']
        files.append(dict(ref=ref, old=old_name, before=old_hash, new=new_name, after=new_hash))
    struct.pack_into('<Q', raw, 56, parent['total_registry_bytes'] + delta)
    (output / CATALOG).write_bytes(raw)
    after = sha(output / CATALOG)
    changed = registry.read_sealed_catalog_index(output / CATALOG, after)
    if changed['directory'] != parent['directory'] or changed['animations'] != parent['animations']:
        raise RuntimeError('Le routage du catalogue a changé')
    print(f'{len(files)} feuilles, {len(selected)} routes, {delta:+} octets actifs')
    return dict(catalog_before=before, catalog_after=after, files=files)


def prepare():
    check(GAME / DLL, PREVIOUS_DLL_SHA)
    STAGE.mkdir()
    receipt = patch_catalog(STAGE)
    receipt.update(dll_before=PREVIOUS_DLL_SHA, dll_after=sha(SOURCE_DLL))
    (STAGE / 'receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')


def atomic_copy(source, destination):
    temporary = destination.with_name(destination.name + '.sprite-v10.tmp')
    with temporary.open('xb') as stream:
        try:
            with source.open('rb') as content:
                shutil.copyfileobj(content, stream)
        except BaseException:
            stream.close()
            temporary.unlink()
            raise
    try:
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def state(receipt, installed):
    key = 'after' if installed else 'before'
    check(ASSETS / CATALOG, receipt[f'catalog_{key}'])
    check(GAME / DLL, receipt[f'dll_{key}'])
    for row in receipt['files']:
        check(ASSETS / row['new' if installed else 'old'], row[key])


def install(receipt):
    closed()
    state(receipt, False)
    check(STAGE / CATALOG, receipt['catalog_after'])
    check(SOURCE_DLL, receipt['dll_after'])
    for row in receipt['files']:
        check(STAGE / row['new'], row['after'])
        if (ASSETS / row['new']).exists():
            raise RuntimeError(f'Feuille V10 déjà présente : {row["new"]}')
    BACKUP.mkdir(parents=True)
    old = BACKUP / 'old-shards'
    old.mkdir()
    shutil.copyfile(STAGE / 'receipt.json', BACKUP / 'receipt.json')
    shutil.copyfile(ASSETS / CATALOG, BACKUP / CATALOG)
    shutil.copyfile(GAME / DLL, BACKUP / DLL)
    check(BACKUP / CATALOG, receipt['catalog_before'])
    check(BACKUP / DLL, receipt['dll_before'])
    with ExitStack() as undo:
        for row in receipt['files']:
            target = ASSETS / row['new']
            atomic_copy(STAGE / row['new'], target)
            undo.callback(target.unlink)
        atomic_copy(SOURCE_DLL, GAME / DLL)
        undo.callback(atomic_copy, BACKUP / DLL, GAME / DLL)
        atomic_copy(STAGE / CATALOG, ASSETS / CATALOG)
        undo.callback(atomic_copy, BACKUP / CATALOG, ASSETS / CATALOG)
        for row in receipt['files']:
            source, saved = ASSETS / row['old'], old / row['old']
            os.replace(source, saved)
            undo.callback(os.replace, saved, source)
        state(receipt, True)
        undo.pop_all()
    print(f'V10 installé : {len(receipt["files"])} feuilles, DLL {receipt["dll_after"][:12]}')


def restore(receipt):
    closed()
    state(receipt, True)
    check(BACKUP / CATALOG, receipt['catalog_before'])
    check(BACKUP / DLL, receipt['dll_before'])
    for row in receipt['files']:
        check(BACKUP / 'old-shards' / row['old'], row['before'])
        if (ASSETS / row['old']).exists():
            raise RuntimeError(f'Feuille d’origine déjà présente : {row["old"]}')
    retired = BACKUP / 'retired-v10'
    retired.mkdir(exist_ok=True)
    if any((retired / row['new']).exists() for row in receipt['files']):
        raise RuntimeError('Le dossier de retrait contient déjà des feuilles V10')
    with ExitStack() as undo:
        for row in receipt['files']:
            target = ASSETS / row['old']
            atomic_copy(BACKUP / 'old-shards' / row['old'], target)
            undo.callback(target.unlink)
        for name, target in ((DLL, GAME / DLL), (CATALOG, ASSETS / CATALOG)):
            shutil.copyfile(target, retired / name)
            atomic_copy(BACKUP / name, target)
            undo.callback(atomic_copy, retired / name, target)
        for row in receipt['files']:
            source, saved = ASSETS / row['new'], retired / row['new']
            os.replace(source, saved)
            undo.callback(os.replace, saved, source)
        state(receipt, False)
        undo.pop_all()
    print('Catalogue, DLL et feuilles d’origine restaurés, SHA-256 vérifiés')


def install_nearest(receipt):
    closed()
    state(receipt, True)
    revision = BACKUP / 'ankheg-nearest.json'
    saved = BACKUP / 'pre-ankheg-nearest.dll'
    if revision.exists() or saved.exists():
        raise RuntimeError('La révision Ankheg existe déjà')
    revised = {'dll_after': sha(NEAREST_DLL)}
    shutil.copyfile(GAME / DLL, saved)
    check(saved, receipt['dll_after'])
    with ExitStack() as undo:
        atomic_copy(NEAREST_DLL, GAME / DLL)
        undo.callback(atomic_copy, saved, GAME / DLL)
        state(dict(receipt, **revised), True)
        undo.callback(revision.unlink, missing_ok=True)
        revision.write_text(json.dumps(revised), encoding='utf-8')
        undo.pop_all()
    print(f'DLL Nearest installé : {revised["dll_after"][:12]}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('prepare', 'install', 'install-nearest', 'status', 'restore'))
    action = cli.parse_args().action
    if action == 'prepare':
        prepare()
        return
    receipt_dir = STAGE if action == 'install' else BACKUP
    receipt = json.loads((receipt_dir / 'receipt.json').read_text(encoding='utf-8'))
    revision = BACKUP / 'ankheg-nearest.json'
    if action in ('status', 'restore') and revision.is_file():
        receipt.update(json.loads(revision.read_text(encoding='utf-8')))
    if action == 'install':
        install(receipt)
    elif action == 'install-nearest':
        install_nearest(receipt)
    elif action == 'restore':
        restore(receipt)
    else:
        installed = sha(ASSETS / CATALOG) == receipt['catalog_after']
        state(receipt, installed)
        print(f'{len(receipt["files"])} feuilles V10 et DLL vérifiés' if installed else 'État d’origine vérifié')


if __name__ == '__main__':
    main()
