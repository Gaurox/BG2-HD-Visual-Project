"""Project the accepted v21 renderer over the retained beta.2 r14 x2 splash."""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, DLL, ROOT, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import CONTENT, RELEASE, RUNTIME, pin, project_combined_renderer, write_archive
from prepare_beta2_r10 import REGISTRY as WATER_REGISTRY, load, verify_dll_contract
from prepare_beta2_r11 import VERSION, VARIANT, archive_path, receipt_path

PARENT, REVISION, STARTUP = 'r14', 'r15', 'splash'
RENDERER = RELEASE / 'release-inputs/renderer/beta.2-r15-v21/InfinityEngine-Enhancer.dll'
RENDERER_SHA = '7E712F2B54BE259A86F6EF5EC28EC4E75C404A964EAD5BAC66811DC3C40E4A0F'
PARENT_RENDERER_SHA = '704C7C51EE549FA61540879551C2CB84E6391EEF010E3D8AF60261BDF90116F3'
SOURCE_COMMIT = '2db9f3395043884b368c81330161eab1c50c97c1'
CANDIDATE = RELEASE / 'manifests/beta.2-r15-projection-candidate.json'


def parent_inputs():
    receipt = load(receipt_path(PARENT, STARTUP))
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent ZIP size differs')
    return receipt, source


def projection(parent, parent_digest):
    renderer = pin(RENDERER, RENDERER_SHA)
    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['area_animation_variant'],
             build['renderer_dll_sha256']) == (VERSION, PARENT, VARIANT, PARENT_RENDERER_SHA)
            and build['startup_launch'].startswith('splash'), 'Invalid r14 x2 parent')
    renderer_bytes = renderer.read_bytes()
    for marker in (b'MPFIX v19 dragon enclosed ground shadow', b'HD transparent border guard active',
                   b'V21 OH7300 fog HD bound', b'V21 area map rectangle replayed after custom video'):
        require(marker in renderer_bytes, f'v21 renderer lacks {marker!r}')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    metadata = {}
    contract = verify_dll_contract(renderer, WATER_REGISTRY)
    project_combined_renderer(parent, build, metadata, renderer, water_contract=contract)
    runtime = json.loads(metadata[RUNTIME])
    runtime['renderer']['creature_sprite_runtime']['interpolation'] = (
        '30 fps tables and native-pose recalage validated with runtime v19; retained by v21')
    metadata[RUNTIME] = json_bytes(runtime)
    header, history = parent.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    metadata['CHANGELOG.md'] = (
        header + f'\n\n## {VERSION} {REVISION} (animations de décor {VARIANT}, {STARTUP})\n\n'
        '- Brumes de décor HD ×2 compatibles avec les anciennes sauvegardes OH7300, sans bordures visibles.\n'
        '- Animations personnalisées recalées dans la carte locale, rectangle vert de caméra au premier plan.\n'
        '- Renderer v21 validé en jeu, compatibilité des effets et sprites de r14 conservée.\n\n'
        + history.lstrip('\n')).encode('utf-8')
    metadata['BUILD-STATUS.txt'] = (
        f'BG2 HD Visual Project {VERSION} {REVISION} - x2 area animations, splash\n'
        'BETA LOCALE. Steam lifecycle pending.\n').encode('ascii')
    metadata[BUILD] = json_bytes(build)
    expected = checksums(parent)
    expected.update({name: sha_bytes(data) for name, data in metadata.items()})
    require(CONTENT not in metadata and build['content_entries'] ==
            json.loads(parent.read(BUILD))['content_entries'], 'Content manifest unexpectedly changed')
    require(sha_bytes(parent.read(CONTENT)) == build['content_manifest_sha256'], 'Content pin differs')
    require(all(PARENT_RENDERER_SHA.encode() not in data for name, data in metadata.items()
                if name.endswith('.json')), 'Stale v19 renderer pin')
    require(expected[DLL] == RENDERER_SHA, 'Renderer pin differs')
    print(f'{len(metadata)} rewritten members; unchanged payload and {len(expected)+1} final members', flush=True)
    return build, expected, metadata


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent, ZipFile(path) as output:
        build, expected, _ = projection(parent, receipt['archive']['sha256'])
        require(checksums(output) == expected, 'Checksums differ from r15 projection')
        require(json.loads(output.read(BUILD)) == build, 'Build manifest differs')
        require(output.read(CONTENT) == parent.read(CONTENT), 'Content differs from r14')
        require(output.read(DLL) == RENDERER.read_bytes(), 'Renderer bytes differ')
        require(len(output.namelist()) == len(expected)+1 and set(output.namelist()) == set(expected) | {CHECKS},
                'Member inventory differs')
    print('BETA2_R15_AREA_X2_SPLASH=PASSED', flush=True)


def package(plan_only):
    receipt, source = parent_inputs()
    output = archive_path(REVISION, STARTUP)
    partial, sidecar = output.with_suffix('.partial.zip'), output.with_suffix('.zip.sha256')
    record_path = receipt_path(REVISION, STARTUP)
    parent_digest = receipt['archive']['sha256']
    if not plan_only:
        require(not any(path.exists() for path in (output, partial, sidecar, record_path, CANDIDATE)),
                'An r15 artifact already exists; preserve it')
        require(sha(source) == parent_digest, 'Parent r14 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata = projection(parent, parent_digest)
        previous = checksums(parent)
        changed = sorted(name for name, data in metadata.items() if sha_bytes(data) != previous[name])
        if plan_only:
            print('Changed members:', ', '.join(changed), flush=True)
            return
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(receipt, revision=REVISION, beta_final_local=False, area_animation_variant=VARIANT,
                  startup=STARTUP, builder='tools/prepare_beta2_r15_area_x2.py',
                  parent=dict(revision=PARENT, sha256=parent_digest), parent_archive_sha256=parent_digest,
                  renderer_sha256=RENDERER_SHA, renderer_dll_sha256=RENDERER_SHA,
                  candidate='manifests/beta.2-r15-projection-candidate.json',
                  fix='Validated v21 OH7300 legacy-save HD fog and custom animation map projection/rectangle',
                  qualification=dict(packaged_payload='Phase 6B, checked against retained r14 x2 splash',
                                     packaged_steam_lifecycle='pending', public_distribution='blocked',
                                     ingame_pending='r15 package install/upgrade/uninstall lifecycle; v21 component QA accepted'))
    record['archive'] = dict(path=output.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                             sha256=digest, members=len(expected)+1, content_entries=build['content_entries'])
    partial.rename(output)
    with sidecar.open('x', encoding='ascii') as stream:
        stream.write(f'{digest}  {output.name}\n')
    with record_path.open('xb') as stream:
        stream.write(json_bytes(record))
    candidate = dict(schema='beta.2-r15-projection-candidate-v1',
                     status='packaged-phase6b-passed-steam-qualification-pending',
                     revision=REVISION, parent=record['parent'], source_commit=SOURCE_COMMIT,
                     renderer_source=RENDERER.relative_to(ROOT).as_posix(), renderer_sha256=RENDERER_SHA,
                     changed_members=changed, content_unchanged=True, archive=record['archive'],
                     qa='v21 accepted on Steam 2026-12-19; log confirms OH7300 x2 and rectangle replay')
    with CANDIDATE.open('xb') as stream:
        stream.write(json_bytes(candidate))
    print(f'{output.name}: {digest} ({output.stat().st_size} bytes)', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true')
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        package(args.plan)
