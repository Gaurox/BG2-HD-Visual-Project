"""Project the accepted v19 sprite and death-particle fixes over r13 x2 splash."""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, ROOT, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import CONTENT, RELEASE, RUNTIME, Projection, pin, project_combined_renderer, write_archive
from prepare_beta2_r10 import REGISTRY as WATER_REGISTRY, load, verify_dll_contract
from prepare_beta2_r11 import VERSION, VARIANT, archive_path, receipt_path, project_sprites


PARENT, REVISION, STARTUP = 'r13', 'r14', 'splash'
SPRITE_CANDIDATE = RELEASE / 'manifests/creature-sprites-30fps-release-candidate-v2.json'
EFFECT_CANDIDATE = RELEASE / 'manifests/spblood-bezier-release-candidate.json'
RECONCILIATION = 'bg2hd/manifests/release-reconciliation.json'
EFFECT_PREFIX = 'iee-assets/effects/'
EFFECT_COMPONENT = 4100


def project_death_particles(project, candidate):
    source = ROOT / candidate['source_folder']
    for name, old in candidate['before'].items():
        destination = EFFECT_PREFIX + name
        row = project.row(EFFECT_COMPONENT, destination)
        require(row['sha256'].upper() == old['sha256'] and row['bytes'] == old['bytes'],
                f'Unexpected r13 effect file: {destination}')
    changed = []
    for name, current in candidate['after'].items():
        if current == candidate['before'][name]:
            continue
        path = pin(source / name, current['sha256'])
        require(path.stat().st_size == current['bytes'], f'Effect file size differs: {name}')
        destination = EFFECT_PREFIX + name
        project.project_file(EFFECT_COMPONENT, destination, path, current['sha256'])
        changed.append(destination)
    project.refresh(EFFECT_COMPONENT, *changed)
    project.runtime['renderer']['effect_animation_runtime']['death_particles'] = {
        'resources': ['SPBLOOD', 'SPCHUNKS', 'X33N31'],
        'status': 'SPBLOOD HD contours accepted on Steam dev; SPCHUNKS runtime route verified',
        'manifest_sha256': candidate['after']['manifest.json']['sha256'],
    }
    return changed


def parent_inputs():
    receipt = load(receipt_path(PARENT, STARTUP))
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent ZIP size differs')
    return receipt, source


def projection(parent, parent_digest):
    sprites = load(SPRITE_CANDIDATE)
    effects = load(EFFECT_CANDIDATE)
    renderer = pin(ROOT / sprites['renderer']['source'], sprites['renderer']['sha256'])
    require(effects['renderer_required_sha256'] == sprites['renderer']['sha256'], 'Renderer contract differs')
    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['area_animation_variant']) ==
            (VERSION, PARENT, VARIANT) and build['startup_launch'].startswith('splash'), 'Invalid r13 x2 parent')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    renderer_bytes = renderer.read_bytes()
    for marker in (b'MPFIX v19 dragon enclosed ground shadow', b'EnableCreatureSpriteInterpolation',
                   b'GROUND_ICON_DRAW', b'SPBLOOD'):
        require(marker in renderer_bytes, f'v19 renderer lacks {marker!r}')
    metadata = {}
    contract = verify_dll_contract(renderer, WATER_REGISTRY)
    project_combined_renderer(parent, build, metadata, renderer, water_contract=contract)
    project = Projection(parent, metadata)
    stale = project_sprites(project, source_folder=ROOT / sprites['source_folder'],
                            catalog_sha=sprites['catalog']['sha256'])
    runtime_sprites = project.runtime['renderer']['creature_sprite_runtime']
    require(runtime_sprites['compact_shards'] == sprites['catalog']['shards'], 'Sprite shard count differs')
    runtime_sprites.update(interpolation='30 fps tables, validated native-pose recalage and runtime v19',
                           qa='331/331 animation IDs accepted on Steam dev')
    changed_effects = project_death_particles(project, effects)
    reconciliation = project.read_json(RECONCILIATION)
    reconciliation['creature_sprites'] = {
        'component_id': 4200, 'catalog_sha256': sprites['catalog']['sha256'],
        'shards': sprites['catalog']['shards'], 'animations': sprites['qa']['accepted'],
        'qa': sprites['qa']['record'], 'inventory': sprites['inventory'],
    }
    reconciliation['effects']['death_particles'] = {
        'manifest_sha256': effects['after']['manifest.json']['sha256'], 'qa': effects['qa'],
        'modified_files': changed_effects,
    }
    metadata[RECONCILIATION] = json_bytes(reconciliation)
    data = metadata[RECONCILIATION]
    project.runtime['renderer']['map_water_runtime']['evidence'].update(
        bytes=len(data), sha256=sha_bytes(data))
    project.finish(build)
    header, history = parent.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    metadata['CHANGELOG.md'] = (
        header + f'\n\n## {VERSION} {REVISION} (animations de décor {VARIANT}, {STARTUP})\n\n'
        '- 331 animations de créatures HD et interpolation à 30 i/s validées sur Steam dev.\n'
        '- Raccords, ombres, transparence, palettes, équipements et stabilité HD corrigés.\n'
        '- Correction du clipping des objets au sol.\n'
        '- Particules de mort en HD et contours Bézier de SPBLOOD.\n\n' + history.lstrip('\n')
    ).encode('utf-8')
    metadata['BUILD-STATUS.txt'] = (
        f'BG2 HD Visual Project {VERSION} {REVISION} - x2 area animations, splash\n'
        'BETA LOCALE. Steam lifecycle pending.\n'
    ).encode('ascii')
    metadata[BUILD] = json_bytes(build)
    expected = {name: digest for name, digest in project.original.items() if name not in project.removed}
    expected.update({name: digest for name, (_, digest) in project.files.items()})
    expected.update({name: sha_bytes(data) for name, data in metadata.items()})
    content = json.loads(metadata[CONTENT])['entries']
    sprite_rows = [row for row in content if row['component_id'] == 4200]
    require(len(sprite_rows) == sprites['catalog']['shards'] + 1, 'Unexpected component 4200 inventory')
    shipped = {row['destination']: row['sha256'].upper() for row in content}
    for target in project.runtime['renderer']['startup_loading']['refresh_components']:
        for dest, digest in target['files'].items():
            require(dest not in shipped or digest.upper() == shipped[dest], f'Stale upgrade pin: {dest}')
    require(len(changed_effects) == 6, 'Unexpected effect delta size')
    print(f'{len(metadata)} rewritten members, {len(project.files)} projected files, '
          f'{stale} stale sprite sheets removed, {len(expected)+1} final members', flush=True)
    return build, expected, metadata, project.files


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent, ZipFile(path) as output:
        build, expected, _, _ = projection(parent, receipt['archive']['sha256'])
        require(checksums(output) == expected, 'Checksums differ from the r14 projection')
        require(json.loads(output.read(BUILD)) == build, 'Build manifest differs')
        require(len(output.namelist()) == len(expected)+1 and set(output.namelist()) == set(expected) | {CHECKS},
                'Member inventory differs')
    print('BETA2_R14_AREA_X2_SPLASH=PASSED', flush=True)


def package(plan_only):
    receipt, source = parent_inputs()
    output = archive_path(REVISION, STARTUP)
    partial, sidecar = output.with_suffix('.partial.zip'), output.with_suffix('.zip.sha256')
    record_path = receipt_path(REVISION, STARTUP)
    parent_digest = receipt['archive']['sha256']
    if not plan_only:
        require(not any(path.exists() for path in (output, partial, sidecar, record_path)),
                'An r14 artifact already exists; preserve it')
        require(sha(source) == parent_digest, 'Parent r13 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata, files = projection(parent, parent_digest)
        if plan_only:
            return
        write_archive(parent, partial, expected, metadata, files)
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(receipt, revision=REVISION, beta_final_local=False, area_animation_variant=VARIANT,
                  startup=STARTUP, builder='tools/prepare_beta2_r14_area_x2.py',
                  parent=dict(revision=PARENT, sha256=parent_digest), parent_archive_sha256=parent_digest,
                  renderer_sha256=build['renderer_dll_sha256'],
                  renderer_dll_sha256=build['renderer_dll_sha256'],
                  candidate='manifests/beta.2-r14-projection-candidate.json',
                  fix='Validated creature sprites and v19 renderer; HD death particles and SPBLOOD contours',
                  qualification=dict(packaged_payload='Phase 6B, checked against retained r13 x2 splash',
                                     packaged_steam_lifecycle='pending', public_distribution='blocked',
                                     ingame_pending='Fresh install, upgrade, options, uninstall and vanilla restore'))
    record['archive'] = dict(path=output.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                             sha256=digest, members=len(expected)+1, content_entries=build['content_entries'])
    partial.rename(output)
    with sidecar.open('x', encoding='ascii') as stream:
        stream.write(f'{digest}  {output.name}\n')
    with record_path.open('xb') as stream:
        stream.write(json_bytes(record))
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
