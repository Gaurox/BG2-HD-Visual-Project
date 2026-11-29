"""Project accepted map transitions into their existing map components."""

import json
from pathlib import Path

from build_volume_candidate import COPY, MOD, RELEASE, TP2, installed_sizes, json_bytes, require, sha_bytes
from project_ar1300_bridge import (
    AR1512_SCOPE, AR1512_SELECTION, AR1514_SCOPE, AR1514_SELECTION, AR2100_SCOPE, AR2100_SELECTION, AR2806_SELECTION,
    AR3021_SCOPE, AR3021_SELECTION, AR2900_SCOPE, AR2900_SELECTION, CONFIG, MEDIA, RENDERER, ar2806_renderer, manifest_reader, map_blocks, map_event_config_rules,
)
from project_ar1504_trap import GUI, INSTALLER, SHARED_CONFIG, pinned_file, validate_map_contract

DLL = 'bg2hd/renderer/' + RENDERER
OPEN_MEDIA = {'open.mp4', 'open.wav', 'open.bgra', 'closed.bgra', 'matte.alpha'}
EYE_DIRS = tuple(f'EYE{i:02d}' for i in range(1, 6))
EYE_MEDIA = {f'{eye}/{name}' for eye in EYE_DIRS
             for name in ('close.mp4', 'close.wav', 'open.bgra', 'closed.bgra', 'matte.alpha')}
INHERITED = ('ar1300_bridge', 'ar1504_trap', 'ar2806_vine', 'ar3017_glass', 'ar2800_gate02', 'ar2100_shaft')
MANIFESTS = ('content', 'release', 'runtime-compatibility', 'renderer-bundle',
             'release-reconciliation', 'optimization-release')


def map_component(read, content, component):
    script = read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    blocks, index = map_blocks(script, component)
    copies = {dest: member for member, dest in COPY.findall(blocks[index])}
    rows = {row['destination']: row for row in content['entries'] if row['component_id'] == component}
    require(rows.keys() == copies.keys(), f'Component {component} TP2 and content paths differ')
    return blocks, index, copies, rows


def project_ar1512_trap(base, build, metadata, removed, gui_path):
    project_map_event(base, build, metadata, removed, gui_path, 'AR1512')


def project_ar1514_trap(base, build, metadata, removed, gui_path):
    project_map_event(base, build, metadata, removed, gui_path, 'AR1514')


def project_ar3021_eggs(base, build, metadata, removed, gui_path):
    project_map_event(base, build, metadata, removed, gui_path, 'AR3021')


def project_ar2900_eyes(base, build, metadata, removed, gui_path):
    project_map_event(base, build, metadata, removed, gui_path, 'AR2900')


def event_contract(area):
    return {
        'AR1512': (3370, AR1512_SCOPE, AR1512_SELECTION, AR2100_SCOPE, AR2100_SELECTION, (), 'ar1512-trap'),
        'AR1514': (3390, AR1514_SCOPE, AR1514_SELECTION, AR1512_SCOPE, AR1512_SELECTION, ('ar1512_trap',), None),
        'AR3021': (3960, AR3021_SCOPE, AR3021_SELECTION, AR1514_SCOPE, AR1514_SELECTION,
                   ('ar1512_trap', 'ar1514_trap'), 'ar3021-eggs'),
        'AR2900': (2920, AR2900_SCOPE, AR2900_SELECTION, AR3021_SCOPE, AR3021_SELECTION,
                   ('ar1512_trap', 'ar1514_trap', 'ar3021_eggs'), None),
    }[area]


def media_contract(area):
    if area == 'AR2900':
        return 'EYE01-EYE05', 'ar2900_eyes', EYE_MEDIA, {'close': 56}, 'EYE01/matte.alpha'
    if area == 'AR3021':
        return 'EGG01+EGG02', 'ar3021_eggs', OPEN_MEDIA, {'open': 73}, 'matte.alpha'
    return 'TRAP01', f'{area.lower()}_trap', OPEN_MEDIA | {'close.mp4', 'close.wav'}, {'close': 22, 'open': 39}, 'matte.alpha'


def project_map_event(base, build, metadata, removed, gui_path, area):
    component, scope_key, selection, parent_key, parent_selection, extra, patch_name = event_contract(area)
    object_name, runtime_key, expected_media, expected_frames, _ = media_contract(area)
    patch_path = f'bg2hd/tools/{patch_name}.tph' if patch_name else None
    owner = f'map-{area.lower()}'
    destination_root = MEDIA + area + '/'
    inherited = INHERITED + extra
    candidate = json.loads((RELEASE / selection).read_bytes())
    patch = candidate.get('game_patch')
    qa = json.loads(pinned_file(candidate['qa'], normalize_text=True))
    production = json.loads(pinned_file(candidate['production'], normalize_text=True))
    renderer = candidate['renderer']
    media = candidate['media']
    terrain = candidate['map_contract']
    require((candidate['area'], candidate['object'], candidate['component_id'], candidate['component_label'],
             candidate['destination'], candidate['selection'], candidate['activation']) ==
            (area, object_name, component, owner, destination_root, 'user-accepted', CONFIG) and
            (qa['area'], qa['object'], qa['result']) == (area, object_name, 'validated') and
            qa['installation_receipt']['dll_sha256'].upper() == renderer['sha256'] and
            qa['production']['media_manifest'] == candidate['production']['path'],
            f'{area} acceptance differs from the candidate')
    if area == 'AR2900':
        production_media = {f'{eye}/{name}': sha for eye, row in production['eyes'].items()
                            for name, sha in row['assets'].items()}
        production_frames = {'close': production['frames']}
        require(candidate['event']['eyes'] == {eye: {key: row[key] for key in
                ('world_rect_x1', 'media_size', 'matte_ellipse_px')} for eye, row in production['eyes'].items()},
                'AR2900 eye geometry differs from accepted production')
    else:
        production_media = production['assets']
        production_frames = {direction: row['frames'] for direction, row in production['sources'].items()}
    require(set(media) == expected_media and
            {name: ref['sha256'].lower() for name, ref in media.items()} == production_media and
            {f'{area}.TIS': terrain['TIS'], f'{area}.WED': terrain['WED_fast_map'], **terrain['pages']} ==
            {name: digest.upper() for name, digest in production['map'].items()} and
            candidate['event']['frames'] == production_frames ==
            expected_frames,
            f'{area} media or terrain differs from accepted production')
    require((patch is not None) == bool(patch_path) and
            (patch is None or (patch['stock_sha256'].lower(), patch['expected_vanilla_result_sha256'].lower()) ==
             (production['script']['stock_sha256'], production['script']['sha256'])),
            f'{area} script binding differs from accepted production')

    read = manifest_reader(base, metadata)
    content, release, runtime, bundle, reconciliation, optimization = (
        json.loads(read(f'{MOD}{name}.json')) for name in MANIFESTS)
    scope = release['content_scope']
    vine = json.loads(read(MOD + Path(AR2806_SELECTION).name))
    require(scope_key not in scope and scope.get(parent_key) == parent_selection
            == renderer['parent_candidate'] and
            ar2806_renderer(read, release, vine)['sha256'] == renderer['parent_sha256'] and
            runtime['owned_ini_keys'][CONFIG['owner']][CONFIG['section']][CONFIG['key']] == CONFIG['value'],
            f'{area} requires the shared renderer from {parent_selection}')
    blocks, index, copies, rows = map_component(read, content, component)
    require(not any(dest.startswith(destination_root) for _, dest in COPY.findall(''.join(blocks))),
            f'Unexpected existing {area} projection')
    validate_map_contract(read, candidate, rows, copies)

    rules = [f'  MKDIR ~{destination_root.rstrip("/")}~\n']
    if area == 'AR2900':
        rules.extend(f'  MKDIR ~{destination_root}{eye}~\n' for eye in EYE_DIRS)
    for name, ref in sorted(media.items()):
        member = f'bg2hd/payload/{owner}/{name}'
        destination = destination_root + name
        metadata[member] = pinned_file(ref)
        rules.append(f'  COPY_LARGE ~{member}~ ~{destination}~\n')
        content['entries'].append(dict(
            component_id=component, component_label=owner, payload_group=owner, kind='map', area=area,
            source=ref['path'], source_run=Path(candidate['production']['path']).parent.as_posix(), destination=destination,
            bytes=ref['bytes'], sha256=ref['sha256'], qa_status='validated', scale=4,
            model=f'{area}-TrapVideo-v1' if object_name == 'TRAP01' else f'{area}-EventVideo-v1', install_order=component, replaces_component_output=False))
    if patch:
        rules.append(f'  INCLUDE ~{patch_path}~\n')
        metadata[patch_path] = pinned_file(patch['patch'], normalize_text=True)
    blocks[index] = blocks[index].rstrip('\n') + '\n' + ''.join(rules) + map_event_config_rules(area) + '\n'
    metadata[TP2] = ''.join(blocks).encode('utf-8')

    dll = pinned_file(renderer)
    contract = runtime['renderer']
    water = contract['map_water_runtime']
    renderer_entry, = (file for file in bundle['files'] if file['path'] == RENDERER)
    require(renderer_entry['sha256'] == sha_bytes(read(DLL)) == renderer['parent_sha256'] and
            all(contract[key]['renderer_sha256'] == renderer['parent_sha256'] for key in inherited) and
            water['build_contract'] == renderer['route2_build_contract'] and
            all(marker in dll for marker in (water['build_contract'].encode('ascii'), b'GATE02',
                b'AR2100 TRAP native sealed tiles released', b'AR1512', area.encode('ascii'),
                b'AR3017 GLASS01 native broken tiles released',
                b'AR2806 VINE 3 native tile deferral and floating text hooks installed',
                'death.bc1'.encode('utf-16le'), 'idle.bc1'.encode('utf-16le'))),
            f'{area} renderer lacks the inherited or new contracts')
    digest = renderer['sha256']
    renderer_entry.update(bytes=renderer['bytes'], sha256=digest)
    bundle['build_environment'] = renderer['build_environment']
    metadata[DLL] = dll
    for key in inherited:
        contract[key]['renderer_sha256'] = digest
    contract[runtime_key] = dict(
        component_id=component, area=area, object=object_name, config_owner=CONFIG['owner'],
        renderer_sha256=digest, media_sha256={name: row['sha256'] for name, row in media.items()})
    contract['active_development_install'].update(
        path=RENDERER, bytes=renderer['bytes'], sha256=digest, qa_evidence=selection)
    contract['reproducible_source_build'].update(
        output_bytes=renderer['bytes'], output_sha256=digest,
        build_status=f'Validated {area} renderer with inherited map events and Route 2 registry.')
    reconciliation['renderer'].update(sha256=digest, source=renderer['path'])
    evidence = json_bytes(reconciliation)
    water['dll_sha256'] = digest
    water['evidence'].update(bytes=len(evidence), sha256=sha_bytes(evidence))

    installer = (RELEASE / INSTALLER).read_bytes()
    gui = gui_path.read_bytes()
    require(runtime_key.encode('ascii') in installer and installer in gui and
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
    release['manifest_files'].append(selection)
    scope[scope_key] = selection
    release['blocking_conditions'].append(f"{runtime_key.replace('_', '-')}-packaged-install-upgrade-and-gameplay-pending")
    changelog = read('CHANGELOG.md').decode('utf-8').replace('\r\n', '\n')
    heading = f"## {build['version']} — candidat local\n\n"
    require(changelog.count(heading) == 1, 'Missing current release changelog')
    note = {
        'AR1512': '- Anime la fermeture et l’ouverture des blocs piégés de Spellhold (AR1512).\n',
        'AR1514': '- Ajoute les transitions du mur mobile de Spellhold (AR1514), déclenchables via la console.\n',
        'AR3021': '- Anime l’ouverture des deux capsules illithids de la Tour de Garde (AR3021).\n',
        'AR2900': '- Anime la fermeture et la pétrification des cinq yeux de la porte de l’Abîme (AR2900).\n',
    }[area]
    metadata['CHANGELOG.md'] = changelog.replace(heading, heading + note, 1).encode('utf-8')
    metadata[MOD + Path(selection).name] = json_bytes(candidate)
    for name, value in zip(MANIFESTS, (content, release, runtime, bundle, reconciliation, optimization)):
        metadata[f'{MOD}{name}.json'] = json_bytes(value)
    build['content_manifest_sha256'] = sha_bytes(metadata[f'{MOD}content.json'])


def verify_ar1512_archive(archive):
    return verify_map_event_archive(archive, 'AR1512')


def verify_ar1514_archive(archive):
    return verify_map_event_archive(archive, 'AR1514')


def verify_ar3021_archive(archive):
    return verify_map_event_archive(archive, 'AR3021')


def verify_ar2900_archive(archive):
    return verify_map_event_archive(archive, 'AR2900')


def verify_map_event_archive(archive, area):
    component, scope_key, selection, _, _, additional_inherited, patch_name = event_contract(area)
    _, runtime_key, expected_media, _, matte_path = media_contract(area)
    patch_path = f'bg2hd/tools/{patch_name}.tph' if patch_name else None
    destination_root = MEDIA + area + '/'
    inherited = INHERITED + additional_inherited
    read = archive.read
    release = json.loads(read(f'{MOD}release.json'))
    scope = release['content_scope']
    if scope_key not in scope:
        return False
    require(scope[scope_key] == selection, f'Unexpected {area} selection')
    candidate = json.loads(read(MOD + Path(selection).name))
    blocks, index, copies, rows = map_component(read, json.loads(read(f'{MOD}content.json')), component)
    media = candidate['media']
    require(set(media) == expected_media and blocks[index].count(map_event_config_rules(area)) == 1 and
            sorted(dest for _, dest in COPY.findall(''.join(blocks)) if dest.startswith(destination_root)) ==
            sorted(destination_root + name for name in media), f'{area} installer ownership differs')
    validate_map_contract(read, candidate, rows, copies)
    for name, record in media.items():
        dest = destination_root + name
        data = read(copies[dest])
        require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']) ==
                (rows[dest]['bytes'], rows[dest]['sha256']), f'Wrong {area} media: {name}')
    if patch_path:
        patch = candidate['game_patch']['patch']
        data = read(patch_path)
        require(blocks[index].count(f'  INCLUDE ~{patch_path}~\n') == 1 and
                (len(data), sha_bytes(data)) == (patch['bytes'], patch['sha256']), f'Wrong {area} script patch')
    runtime = json.loads(read(f'{MOD}runtime-compatibility.json'))['renderer']
    event = runtime[runtime_key]
    dll = read(DLL)
    digest = sha_bytes(dll)
    active = ar2806_renderer(read, release, json.loads(read(MOD + Path(AR2806_SELECTION).name)))
    require((len(dll), digest) == (active['bytes'], active['sha256']) and
            digest == event['renderer_sha256'] == runtime['map_water_runtime']['dll_sha256'] and
            all(runtime[key]['renderer_sha256'] == digest for key in inherited) and
            event['component_id'] == component and event['config_owner'] == CONFIG['owner'] and
            event['media_sha256'] == {name: row['sha256'] for name, row in media.items()} and
            f'{area}/{matte_path}'.encode('ascii') in read(SHARED_CONFIG) and read(INSTALLER) in read(GUI),
            f'{area} shared renderer, media or installer differs')
    return True
