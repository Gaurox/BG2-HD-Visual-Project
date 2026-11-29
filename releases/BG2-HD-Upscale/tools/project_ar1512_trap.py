"""Project the two accepted Spellhold transitions into the AR1512 map component."""

import json
from pathlib import Path

from build_volume_candidate import COPY, MOD, RELEASE, TP2, installed_sizes, json_bytes, require, sha_bytes
from project_ar1300_bridge import (
    AR1512_SCOPE, AR1512_SELECTION, AR2100_SCOPE, AR2100_SELECTION, AR2806_SELECTION,
    CONFIG, MEDIA, RENDERER, ar2806_renderer, manifest_reader, map_blocks, map_event_config_rules,
)
from project_ar1504_trap import GUI, INSTALLER, SHARED_CONFIG, pinned_file, validate_map_contract

AREA, OBJECT, COMPONENT, OWNER = 'AR1512', 'TRAP01', 3370, 'map-ar1512'
DESTINATION = MEDIA + AREA + '/'
PACKAGE_SELECTION = MOD + Path(AR1512_SELECTION).name
DLL = 'bg2hd/renderer/' + RENDERER
PATCH = 'bg2hd/tools/ar1512-trap.tph'
INCLUDE = f'  INCLUDE ~{PATCH}~\n'
NAMES = {'close.mp4', 'open.mp4', 'close.wav', 'open.wav', 'open.bgra', 'closed.bgra', 'matte.alpha'}
INHERITED = ('ar1300_bridge', 'ar1504_trap', 'ar2806_vine', 'ar3017_glass', 'ar2800_gate02', 'ar2100_shaft')
MANIFESTS = ('content', 'release', 'runtime-compatibility', 'renderer-bundle',
             'release-reconciliation', 'optimization-release')


def map_component(read, content):
    script = read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    blocks, index = map_blocks(script, COMPONENT)
    copies = {dest: member for member, dest in COPY.findall(blocks[index])}
    rows = {row['destination']: row for row in content['entries'] if row['component_id'] == COMPONENT}
    require(rows.keys() == copies.keys(), 'AR1512 TP2 and content paths differ')
    return blocks, index, copies, rows


def project_ar1512_trap(base, build, metadata, removed, gui_path):
    candidate = json.loads((RELEASE / AR1512_SELECTION).read_bytes())
    qa = json.loads(pinned_file(candidate['qa'], normalize_text=True))
    production = json.loads(pinned_file(candidate['production'], normalize_text=True))
    renderer = candidate['renderer']
    media = candidate['media']
    terrain = candidate['map_contract']
    require((candidate['area'], candidate['object'], candidate['component_id'], candidate['component_label'],
             candidate['destination'], candidate['selection'], candidate['activation']) ==
            (AREA, OBJECT, COMPONENT, OWNER, DESTINATION, 'user-accepted', CONFIG) and
            (qa['area'], qa['object'], qa['result']) == (AREA, OBJECT, 'validated') and
            qa['installation_receipt']['dll_sha256'].upper() == renderer['sha256'] and
            qa['production']['media_manifest'] == candidate['production']['path'],
            'AR1512 acceptance differs from the candidate')
    require(set(media) == NAMES and
            {name: ref['sha256'].lower() for name, ref in media.items()} == production['assets'] and
            {f'{AREA}.TIS': terrain['TIS'], f'{AREA}.WED': terrain['WED_fast_map'], **terrain['pages']} ==
            {name: digest.upper() for name, digest in production['map'].items()} and
            candidate['game_patch']['stock_sha256'].lower() == production['script']['stock_sha256'] and
            candidate['game_patch']['expected_vanilla_result_sha256'].lower() == production['script']['sha256'] and
            candidate['event']['frames'] == {d: row['frames'] for d, row in production['sources'].items()} ==
            {'close': 22, 'open': 39},
            'AR1512 media or terrain differs from accepted production')

    read = manifest_reader(base, metadata)
    content, release, runtime, bundle, reconciliation, optimization = (
        json.loads(read(f'{MOD}{name}.json')) for name in MANIFESTS)
    scope = release['content_scope']
    vine = json.loads(read(MOD + Path(AR2806_SELECTION).name))
    require(AR1512_SCOPE not in scope and scope.get(AR2100_SCOPE) == AR2100_SELECTION
            == renderer['parent_candidate'] and
            ar2806_renderer(read, release, vine)['sha256'] == renderer['parent_sha256'] and
            runtime['owned_ini_keys'][CONFIG['owner']][CONFIG['section']][CONFIG['key']] == CONFIG['value'],
            'AR1512 requires the shared renderer from the AR2100 package')
    blocks, index, copies, rows = map_component(read, content)
    require(not any(dest.startswith(DESTINATION) for _, dest in COPY.findall(''.join(blocks))),
            'Unexpected existing AR1512 projection')
    validate_map_contract(read, candidate, rows, copies)

    rules = [f'  MKDIR ~{DESTINATION.rstrip("/")}~\n']
    for name, ref in sorted(media.items()):
        member = f'bg2hd/payload/{OWNER}/{name}'
        destination = DESTINATION + name
        metadata[member] = pinned_file(ref)
        rules.append(f'  COPY_LARGE ~{member}~ ~{destination}~\n')
        content['entries'].append(dict(
            component_id=COMPONENT, component_label=OWNER, payload_group=OWNER, kind='map', area=AREA,
            source=ref['path'], source_run=Path(ref['path']).parents[1].as_posix(), destination=destination,
            bytes=ref['bytes'], sha256=ref['sha256'], qa_status='validated', scale=4,
            model='AR1512-TrapVideo-v1', install_order=COMPONENT, replaces_component_output=False))
    blocks[index] = blocks[index].rstrip('\n') + '\n' + ''.join(rules) + INCLUDE + map_event_config_rules(AREA) + '\n'
    metadata[TP2] = ''.join(blocks).encode('utf-8')
    metadata[PATCH] = pinned_file(candidate['game_patch']['patch'], normalize_text=True)

    dll = pinned_file(renderer)
    contract = runtime['renderer']
    water = contract['map_water_runtime']
    renderer_entry, = (file for file in bundle['files'] if file['path'] == RENDERER)
    require(renderer_entry['sha256'] == sha_bytes(read(DLL)) == renderer['parent_sha256'] and
            all(contract[key]['renderer_sha256'] == renderer['parent_sha256'] for key in INHERITED) and
            water['build_contract'] == renderer['route2_build_contract'] and
            all(marker in dll for marker in (water['build_contract'].encode('ascii'), b'GATE02',
                b'AR2100 TRAP native sealed tiles released', b'AR1512',
                b'AR3017 GLASS01 native broken tiles released',
                b'AR2806 VINE 3 native tile deferral and floating text hooks installed',
                'death.bc1'.encode('utf-16le'), 'idle.bc1'.encode('utf-16le'))),
            'AR1512 renderer lacks the inherited or new contracts')
    digest = renderer['sha256']
    renderer_entry.update(bytes=renderer['bytes'], sha256=digest)
    bundle['build_environment'] = renderer['build_environment']
    metadata[DLL] = dll
    for key in INHERITED:
        contract[key]['renderer_sha256'] = digest
    contract['ar1512_trap'] = dict(
        component_id=COMPONENT, area=AREA, object=OBJECT, config_owner=CONFIG['owner'],
        renderer_sha256=digest, media_sha256={name: row['sha256'] for name, row in media.items()})
    contract['active_development_install'].update(
        path=RENDERER, bytes=renderer['bytes'], sha256=digest, qa_evidence=AR1512_SELECTION)
    contract['reproducible_source_build'].update(
        output_bytes=renderer['bytes'], output_sha256=digest,
        build_status='Validated AR1512 renderer with inherited map events and Route 2 registry.')
    reconciliation['renderer'].update(sha256=digest, source=renderer['path'])
    evidence = json_bytes(reconciliation)
    water['dll_sha256'] = digest
    water['evidence'].update(bytes=len(evidence), sha256=sha_bytes(evidence))

    installer = (RELEASE / INSTALLER).read_bytes()
    gui = gui_path.read_bytes()
    require(b"'ar1512_trap'" in installer and installer in gui and
            read('bg2hd/tools/bg2hd-install-selection.ps1') in gui and read(f'{MOD}install-options.json') in gui,
            'Rebuild the GUI using the updated installer and the parent selection catalog')
    metadata[INSTALLER] = installer
    metadata[SHARED_CONFIG] = (RELEASE / SHARED_CONFIG).read_bytes()
    metadata[GUI] = gui
    build['visual_installer'] = dict(bytes=len(gui), sha256=sha_bytes(gui))

    destinations, sizes = installed_sizes(content['entries'])
    installed = dict(destinations=destinations, by_kind=sizes, content_bytes=sum(sizes.values()),
                     renderer_manifest_bytes=sum(file['bytes'] for file in bundle['files']))
    optimization['installed'].update(installed)
    build['installed_payload'].update(installed)
    build['renderer_dll_sha256'] = optimization['renderer_sha256'] = digest
    build['content_entries'] = len(content['entries'])
    build['archive_payload_files'] = sum(name.startswith('bg2hd/payload/')
                                        for name in (set(base.namelist()) - removed) | metadata.keys())
    build['validated_in_game'] = False
    release['manifest_files'].append(AR1512_SELECTION)
    scope[AR1512_SCOPE] = AR1512_SELECTION
    release['blocking_conditions'].append('ar1512-trap-packaged-install-upgrade-and-gameplay-pending')
    changelog = read('CHANGELOG.md').decode('utf-8').replace('\r\n', '\n')
    heading = f"## {build['version']} — candidat local\n\n"
    require(changelog.count(heading) == 1, 'Missing current release changelog')
    note = '- Anime la fermeture et l’ouverture des blocs piégés de Spellhold (AR1512).\n'
    metadata['CHANGELOG.md'] = changelog.replace(heading, heading + note, 1).encode('utf-8')
    metadata[PACKAGE_SELECTION] = json_bytes(candidate)
    for name, value in zip(MANIFESTS, (content, release, runtime, bundle, reconciliation, optimization)):
        metadata[f'{MOD}{name}.json'] = json_bytes(value)
    build['content_manifest_sha256'] = sha_bytes(metadata[f'{MOD}content.json'])


def verify_ar1512_archive(archive):
    read = archive.read
    release = json.loads(read(f'{MOD}release.json'))
    scope = release['content_scope']
    if AR1512_SCOPE not in scope:
        return False
    require(scope[AR1512_SCOPE] == AR1512_SELECTION, 'Unexpected AR1512 selection')
    candidate = json.loads(read(PACKAGE_SELECTION))
    blocks, index, copies, rows = map_component(read, json.loads(read(f'{MOD}content.json')))
    media = candidate['media']
    require(set(media) == NAMES and blocks[index].count(map_event_config_rules(AREA)) == 1 and
            sorted(dest for _, dest in COPY.findall(''.join(blocks)) if dest.startswith(DESTINATION)) ==
            sorted(DESTINATION + name for name in media) and blocks[index].count(INCLUDE) == 1, 'AR1512 installer ownership differs')
    validate_map_contract(read, candidate, rows, copies)
    for name, record in media.items():
        dest = DESTINATION + name
        data = read(copies[dest])
        require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']) ==
                (rows[dest]['bytes'], rows[dest]['sha256']), f'Wrong AR1512 media: {name}')
    patch = candidate['game_patch']['patch']
    data = read(PATCH)
    require((len(data), sha_bytes(data)) == (patch['bytes'], patch['sha256']), 'Wrong AR1512 script patch')
    runtime = json.loads(read(f'{MOD}runtime-compatibility.json'))['renderer']
    event = runtime['ar1512_trap']
    dll = read(DLL)
    digest = sha_bytes(dll)
    require((len(dll), digest) == (candidate['renderer']['bytes'], candidate['renderer']['sha256']) and
            digest == event['renderer_sha256'] == runtime['map_water_runtime']['dll_sha256'] and
            all(runtime[key]['renderer_sha256'] == digest for key in INHERITED) and
            event['component_id'] == COMPONENT and event['config_owner'] == CONFIG['owner'] and
            event['media_sha256'] == {name: row['sha256'] for name, row in media.items()} and
            b'AR1512/matte.alpha' in read(SHARED_CONFIG) and read(INSTALLER) in read(GUI),
            'AR1512 shared renderer, media or installer differs')
    return True
