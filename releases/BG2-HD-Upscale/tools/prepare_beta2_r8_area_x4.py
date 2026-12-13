"""Build beta.2 r8 x4: r7 x4 with libdeflate PVRZ decompression enabled by the Core.

libdeflate (P1.1, SUIVI_OPTIMISATION_HD.md) is compiled into the r6/r7 renderer but
EnablePvrLibdeflate defaults to false and no package ever wrote it. It was retained by
the user after the PC pro test of 2026-11-26. r8 adds the key to the Core-owned INI
values ([Rendering]); every other r7 x4 member is copied byte for byte.
"""

import argparse
import json
from pathlib import Path
import subprocess

from build_volume_candidate import BUILD, MOD, ROOT, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import DIST, write_archive
from zipfile import ZipFile


RELEASE = ROOT / 'releases/BG2-HD-Upscale'
PARENT = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r7-area-animations-x4.zip'
PARENT_RECEIPT = RELEASE / 'manifests/local-archive-beta.2-r7-area-animations-x4.json'
OUTPUT = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r8-area-animations-x4.zip'
RECEIPT = RELEASE / 'manifests/local-archive-beta.2-r8-area-animations-x4.json'
RUNTIME = MOD + 'runtime-compatibility.json'
STATUS = 'BUILD-STATUS.txt'
CHANGELOG = 'CHANGELOG.md'
PATCHED = {RUNTIME, BUILD, STATUS, CHANGELOG}
OWNER, SECTION, KEY, VALUE = 'core-steam', 'Rendering', 'EnablePvrLibdeflate', 'true'


def load(path):
    return json.loads(path.read_bytes())


def patched_runtime(raw):
    runtime = json.loads(raw)
    core = runtime['owned_ini_keys'][OWNER]
    require(SECTION not in core, 'Core already owns [Rendering] keys')
    core[SECTION] = {KEY: VALUE}
    return json_bytes(runtime)


def metadata_for(parent):
    build = json.loads(parent.read(BUILD))
    require(build['revision'] == 'r7' and build['area_animation_variant'] == 'x4', 'Parent is not r7 x4')
    build.update(revision='r8', source_archive_sha256=load(PARENT_RECEIPT)['archive']['sha256'], validated_in_game=False)
    header, history = parent.read(CHANGELOG).decode('utf-8-sig').split('\n', 1)
    changelog = (header + '\n\n## 0.1.0-beta.2 r8\n\n'
                 '- Active la décompression PVRZ rapide (libdeflate) : ouverture de la carte de zone plus fluide.\n\n'
                 + history.lstrip('\n'))
    return {
        RUNTIME: patched_runtime(parent.read(RUNTIME)),
        BUILD: json_bytes(build),
        STATUS: b'BG2 HD Visual Project 0.1.0-beta.2 r8 - x4 area animations variant\nBETA LOCALE. Steam lifecycle pending.\n',
        CHANGELOG: changelog.encode(),
    }


def verify_variant(path):
    """Phase 6B hook: r8 x4 differs from r7 x4 only by the Core libdeflate key and metadata."""
    with ZipFile(PARENT) as parent, ZipFile(path) as variant:
        original, expected = checksums(parent), checksums(variant)
        require(set(original) == set(expected), 'r8 x4 inventory differs from r7 x4')
        difference = {name for name, digest in expected.items() if original[name] != digest}
        require(difference <= PATCHED and RUNTIME in difference, f'Unexpected r8 changes: {sorted(difference - PATCHED)}')
        require(variant.read(RUNTIME) == patched_runtime(parent.read(RUNTIME)), 'Runtime contract differs beyond libdeflate')
        build = json.loads(variant.read(BUILD))
        require(build['revision'] == 'r8' and build['area_animation_variant'] == 'x4' and
                build['source_archive_sha256'] == load(PARENT_RECEIPT)['archive']['sha256'], 'Unexpected r8 build manifest')
        dll = variant.read('bg2hd/renderer/InfinityEngine-Enhancer.dll')
        require(KEY.encode() in dll and b'libdeflate' in dll, 'Renderer cannot read the libdeflate key')
    print('BETA2_R8_AREA_X4=PASSED', flush=True)


def package():
    partial = OUTPUT.with_suffix('.partial.zip')
    sidecar = OUTPUT.with_suffix('.zip.sha256')
    require(not any(p.exists() for p in (OUTPUT, partial, RECEIPT, sidecar)), 'Choose a new r8 x4 destination')
    parent_receipt = load(PARENT_RECEIPT)
    require(sha(PARENT) == parent_receipt['archive']['sha256'], 'Parent r7 x4 digest differs')
    with ZipFile(PARENT) as parent:
        metadata = metadata_for(parent)
        expected = checksums(parent)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(parent_receipt, revision='r8', builder='tools/prepare_beta2_r8_area_x4.py',
                  parent=dict(revision='r7-area-animations-x4', sha256=parent_receipt['archive']['sha256']),
                  parent_archive_sha256=parent_receipt['archive']['sha256'],
                  fix=f'Core owns [{SECTION}] {KEY} = {VALUE}')
    record['archive'] = dict(path=OUTPUT.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size, sha256=digest,
                             members=len(expected) + 1, content_entries=parent_receipt['archive']['content_entries'])
    record['qualification'] = dict(packaged_payload='Phase6B, r7 x4 identity outside the libdeflate key',
                                   packaged_steam_lifecycle='pending', public_distribution='blocked')
    partial.rename(OUTPUT)
    with sidecar.open('x', encoding='ascii') as out:
        out.write(f'{digest}  {OUTPUT.name}\n')
    with RECEIPT.open('xb') as out:
        out.write(json_bytes(record))
    print(f'{OUTPUT.name}: {digest}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    verify_variant(args.verify) if args.verify else package()
