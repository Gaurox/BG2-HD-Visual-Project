"""Build beta.2 r9 x2: r6 x2 with the r7 and r8 fixes, same content as r9 x4 except decor animations.

- r7: bg2hd/tools/bg2hd-map-events.ps1 taken byte for byte from r9 x4 (accepts the 19 TP2 areas).
- r8: the Core writes [Rendering] EnablePvrLibdeflate = true.
- r9: nothing to fix in x2; its refresh pins already match content.json (checked here).
Every other r6 x2 member is copied byte for byte.
"""

import argparse
import json
from pathlib import Path
import re
import subprocess

from build_volume_candidate import BUILD, MOD, ROOT, TP2, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import DIST, write_archive
from zipfile import ZipFile


RELEASE = ROOT / 'releases/BG2-HD-Upscale'
PARENT = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r6.zip'
PARENT_RECEIPT = RELEASE / 'manifests/local-archive-beta.2-r6.json'
X4 = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r9-area-animations-x4.zip'
X4_RECEIPT = RELEASE / 'manifests/local-archive-beta.2-r9-area-animations-x4.json'
OUTPUT = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r9-area-animations-x2.zip'
RECEIPT = RELEASE / 'manifests/local-archive-beta.2-r9-area-animations-x2.json'
SCRIPT = 'bg2hd/tools/bg2hd-map-events.ps1'
RUNTIME = MOD + 'runtime-compatibility.json'
CONTENT = MOD + 'content.json'
STATUS = 'BUILD-STATUS.txt'
CHANGELOG = 'CHANGELOG.md'
PATCHED = {SCRIPT, RUNTIME, BUILD, STATUS, CHANGELOG}
GENERATED = {'override/ZV0413.TIS'}  # written by the installer, absent from content.json


def load(path):
    return json.loads(path.read_bytes())


def area_contract(tp2, script):
    called = set(re.findall(r'bg2hd-map-events\.ps1 -Action \w+ -Area (AR\d{4})', tp2))
    accepted = set(re.findall(r'AR\d{4}', re.search(r"ValidateSet\('AR[^)]*\)", script).group(0)))
    require(called <= accepted, f'Map events refused by the script: {sorted(called - accepted)}')
    return sorted(called)


def patched_runtime(raw, content_raw):
    runtime = json.loads(raw)
    core = runtime['owned_ini_keys']['core-steam']
    require('Rendering' not in core, 'Core already owns [Rendering] keys')
    core['Rendering'] = {'EnablePvrLibdeflate': 'true'}
    shipped = {row['destination']: row['sha256'].upper() for row in json.loads(content_raw)['entries']}
    stale = [(t['component_id'], dest) for t in runtime['renderer']['startup_loading']['refresh_components']
             for dest, digest in t['files'].items() if dest in shipped and shipped[dest] != digest.upper()]
    require(not stale, f'x2 refresh pins differ from content.json: {stale}')
    return json_bytes(runtime)


def x4_script():
    require(sha(X4) == load(X4_RECEIPT)['archive']['sha256'], 'r9 x4 digest differs')
    with ZipFile(X4) as x4:
        return x4.read(SCRIPT)


def metadata_for(parent, script):
    area_contract(parent.read(TP2).decode('utf-8-sig'), script.decode('utf-8-sig'))
    build = json.loads(parent.read(BUILD))
    require(build['revision'] == 'r6' and 'area_animation_variant' not in build, 'Parent is not r6 x2')
    build.update(revision='r9', area_animation_variant='x2', source_archive_sha256=load(PARENT_RECEIPT)['archive']['sha256'],
                 validated_in_game=False)
    header, history = parent.read(CHANGELOG).decode('utf-8-sig').split('\n', 1)
    changelog = (header + '\n\n## 0.1.0-beta.2 r9 (animations de décor x2)\n\n'
                 '- Corrige l’arrêt de WeiDU sur AR0606, AR1607, AR2102 et AR2804 (événements de carte).\n'
                 '- Active la décompression PVRZ rapide (libdeflate).\n\n'
                 + history.lstrip('\n'))
    return {
        SCRIPT: script,
        RUNTIME: patched_runtime(parent.read(RUNTIME), parent.read(CONTENT)),
        BUILD: json_bytes(build),
        STATUS: b'BG2 HD Visual Project 0.1.0-beta.2 r9 - x2 area animations variant\nBETA LOCALE. Steam lifecycle pending.\n',
        CHANGELOG: changelog.encode(),
    }


def verify_variant(path):
    """Phase 6B hook: r9 x2 differs from r6 x2 only by the patched members."""
    with ZipFile(PARENT) as parent, ZipFile(path) as variant:
        original, expected = checksums(parent), checksums(variant)
        require(set(original) == set(expected), 'r9 x2 inventory differs from r6 x2')
        difference = {name for name, digest in expected.items() if original[name] != digest}
        require(difference <= PATCHED and {SCRIPT, RUNTIME} <= difference, f'Unexpected r9 x2 changes: {sorted(difference - PATCHED)}')
        require(variant.read(SCRIPT) == x4_script(), 'Map-event script differs from r9 x4')
        require(variant.read(RUNTIME) == patched_runtime(parent.read(RUNTIME), parent.read(CONTENT)), 'Runtime contract differs')
        build = json.loads(variant.read(BUILD))
        require(build['revision'] == 'r9' and build['area_animation_variant'] == 'x2', 'Unexpected r9 x2 build manifest')
        areas = area_contract(variant.read(TP2).decode('utf-8-sig'), variant.read(SCRIPT).decode('utf-8-sig'))
    print(f'BETA2_R9_AREA_X2=PASSED ({len(areas)} map-event areas)', flush=True)


def package():
    partial = OUTPUT.with_suffix('.partial.zip')
    sidecar = OUTPUT.with_suffix('.zip.sha256')
    require(not any(p.exists() for p in (OUTPUT, partial, RECEIPT, sidecar)), 'Choose a new r9 x2 destination')
    parent_receipt = load(PARENT_RECEIPT)
    require(sha(PARENT) == parent_receipt['archive']['sha256'], 'Parent r6 x2 digest differs')
    script = x4_script()
    with ZipFile(PARENT) as parent:
        metadata = metadata_for(parent, script)
        expected = checksums(parent)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(parent_receipt, revision='r9', area_animation_variant='x2', builder='tools/prepare_beta2_r9_area_x2.py',
                  parent=dict(revision='r6', sha256=parent_receipt['archive']['sha256']),
                  parent_archive_sha256=parent_receipt['archive']['sha256'],
                  fix='r7 map-event script and r8 libdeflate key; same content as r9 x4 except decor animations')
    record['archive'] = dict(path=OUTPUT.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size, sha256=digest,
                             members=len(expected) + 1, content_entries=parent_receipt['archive']['content_entries'])
    record['qualification'] = dict(packaged_payload='Phase6B, r6 x2 identity outside the r7/r8 fixes',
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
