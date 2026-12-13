"""Build beta.2 r9 x4: r8 x4 with upgrade refresh pins matching the shipped payload.

The r6 x4 projection rewrote AR0309 and AR2300 manifest.json but kept the x2 hashes in
renderer.startup_loading.refresh_components, so an upgrade over an existing install
reinstalled component 3008 and then failed ("Actualisation du composant 3008 echouee").
r9 aligns every refresh pin with content.json; every other r8 x4 member is copied byte for byte.
"""

import argparse
import json
from pathlib import Path
import subprocess

from build_volume_candidate import BUILD, MOD, ROOT, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import DIST, write_archive
from zipfile import ZipFile


RELEASE = ROOT / 'releases/BG2-HD-Upscale'
PARENT = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r8-area-animations-x4.zip'
PARENT_RECEIPT = RELEASE / 'manifests/local-archive-beta.2-r8-area-animations-x4.json'
OUTPUT = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r9-area-animations-x4.zip'
RECEIPT = RELEASE / 'manifests/local-archive-beta.2-r9-area-animations-x4.json'
RUNTIME = MOD + 'runtime-compatibility.json'
STATUS = 'BUILD-STATUS.txt'
CHANGELOG = 'CHANGELOG.md'
PATCHED = {RUNTIME, BUILD, STATUS, CHANGELOG}
CONTENT = MOD + 'content.json'
EXPECTED_FIXES = {(3008, 'iee-assets/areas/AR0309/manifest.json'), (3039, 'iee-assets/areas/AR2300/manifest.json')}


def load(path):
    return json.loads(path.read_bytes())


def patched_runtime(raw, content_raw):
    runtime = json.loads(raw)
    shipped = {row['destination']: row['sha256'].upper() for row in json.loads(content_raw)['entries']}
    fixed = set()
    for target in runtime['renderer']['startup_loading']['refresh_components']:
        for dest, digest in target['files'].items():
            if dest in shipped and shipped[dest] != digest.upper():
                target['files'][dest] = shipped[dest]
                fixed.add((int(target['component_id']), dest))
    require(fixed == EXPECTED_FIXES, f'Unexpected refresh pin fixes: {sorted(fixed)}')
    return json_bytes(runtime)


def metadata_for(parent):
    build = json.loads(parent.read(BUILD))
    require(build['revision'] == 'r8' and build['area_animation_variant'] == 'x4', 'Parent is not r8 x4')
    build.update(revision='r9', source_archive_sha256=load(PARENT_RECEIPT)['archive']['sha256'], validated_in_game=False)
    header, history = parent.read(CHANGELOG).decode('utf-8-sig').split('\n', 1)
    changelog = (header + '\n\n## 0.1.0-beta.2 r9\n\n'
                 '- Corrige la mise à jour par-dessus une installation existante (composants 3008 et 3039).\n\n'
                 + history.lstrip('\n'))
    return {
        RUNTIME: patched_runtime(parent.read(RUNTIME), parent.read(CONTENT)),
        BUILD: json_bytes(build),
        STATUS: b'BG2 HD Visual Project 0.1.0-beta.2 r9 - x4 area animations variant\nBETA LOCALE. Steam lifecycle pending.\n',
        CHANGELOG: changelog.encode(),
    }


def verify_variant(path):
    """Phase 6B hook: r9 x4 differs from r8 x4 only by the refresh pins and metadata."""
    with ZipFile(PARENT) as parent, ZipFile(path) as variant:
        original, expected = checksums(parent), checksums(variant)
        require(set(original) == set(expected), 'r9 x4 inventory differs from r8 x4')
        difference = {name for name, digest in expected.items() if original[name] != digest}
        require(difference <= PATCHED and RUNTIME in difference, f'Unexpected r9 changes: {sorted(difference - PATCHED)}')
        require(variant.read(RUNTIME) == patched_runtime(parent.read(RUNTIME), parent.read(CONTENT)), 'Runtime contract differs beyond the refresh pins')
        build = json.loads(variant.read(BUILD))
        require(build['revision'] == 'r9' and build['area_animation_variant'] == 'x4' and
                build['source_archive_sha256'] == load(PARENT_RECEIPT)['archive']['sha256'], 'Unexpected r9 build manifest')
    print('BETA2_R9_AREA_X4=PASSED', flush=True)


def package():
    partial = OUTPUT.with_suffix('.partial.zip')
    sidecar = OUTPUT.with_suffix('.zip.sha256')
    require(not any(p.exists() for p in (OUTPUT, partial, RECEIPT, sidecar)), 'Choose a new r9 x4 destination')
    parent_receipt = load(PARENT_RECEIPT)
    require(sha(PARENT) == parent_receipt['archive']['sha256'], 'Parent r8 x4 digest differs')
    with ZipFile(PARENT) as parent:
        metadata = metadata_for(parent)
        expected = checksums(parent)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(parent_receipt, revision='r9', builder='tools/prepare_beta2_r9_area_x4.py',
                  parent=dict(revision='r8-area-animations-x4', sha256=parent_receipt['archive']['sha256']),
                  parent_archive_sha256=parent_receipt['archive']['sha256'],
                  fix='refresh pins of 3008 AR0309 and 3039 AR2300 manifest.json match content.json')
    record['archive'] = dict(path=OUTPUT.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size, sha256=digest,
                             members=len(expected) + 1, content_entries=parent_receipt['archive']['content_entries'])
    record['qualification'] = dict(packaged_payload='Phase6B, r8 x4 identity outside the refresh pins',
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
