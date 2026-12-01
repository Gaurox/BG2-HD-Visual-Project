"""Pack the accepted AR0204 bridge using the shared renderer already in the parent."""

import json
from pathlib import Path

from build_volume_candidate import COPY, MOD, RELEASE, ROOT, TP2, installed_sizes, json_bytes, require, sha_bytes
from project_ar1300_bridge import (
    AR2806_SELECTION, CONFIG, MEDIA, RENDERER, ar2806_renderer, manifest_reader, map_event_config_rules,
)
from project_ar1504_trap import GUI, INSTALLER, SHARED_CONFIG, pinned_file
from project_ar1512_trap import map_component


AREA, OBJECT, COMPONENT, OWNER = 'AR0204', 'BRIDGE01', 2130, 'map-ar0204'
SELECTION = 'manifests/ar0204-bridge-release-candidate.json'
SCOPE = 'required_ar0204_bridge_candidate'
PACKAGE_SELECTION = MOD + Path(SELECTION).name
DESTINATION = MEDIA + AREA + '/'
NAMES = {'open.mp4', 'close.mp4', 'open.wav', 'close.wav', 'start.bgra', 'end.bgra', 'matte.alpha'}
TRAP_PARENT = 'ar1504-trap-release-candidate.json'
MANIFESTS = ('content', 'release', 'runtime-compatibility', 'optimization-release')


def check_terrain(read, release, candidate, rows, copies):
    contract = candidate['map_contract']
    opening = json.loads(read(f'{MOD}map-opening-install.json'))
    variant, = (row for row in opening['variants'] if row['wed'] == AREA)
    exterior = 'manifests/' + Path(contract['exterior_candidate']).name
    require(release['content_scope']['ar0204_exterior_candidate'] == exterior and
            (variant['hdHash'], variant['wedHash'], variant['patchedHash']) ==
            (contract['TIS'], contract['WED'], ''), 'AR0204 exterior or map variant differs from QA')
    for name, sha in (contract['exterior_sha256_after'] |
                      {f'{AREA}.TIS': contract['TIS'], f'{AREA}.WED': contract['WED']}).items():
        dest = f'override/{name}'
        require(rows[dest]['sha256'] == sha == sha_bytes(read(copies[dest])), f'AR0204 terrain differs: {name}')


def check_renderer(read, release, runtime, candidate):
    intermediate = json.loads(read(MOD + TRAP_PARENT))['renderer']['intermediate_qa']
    accepted = candidate['renderer']
    require(intermediate == {'manifest': SELECTION, 'sha256': accepted['sha256']},
            'The parent does not include the validated AR0204 renderer lineage')
    vine = json.loads(read(MOD + Path(AR2806_SELECTION).name))
    tip = ar2806_renderer(read, release, vine)
    dll = read(f'bg2hd/renderer/{RENDERER}')
    digest = sha_bytes(dll)
    contract = runtime['renderer']
    require((len(dll), digest) == (tip['bytes'], tip['sha256']) and
            digest == contract['ar1300_bridge']['renderer_sha256'] == contract['map_water_runtime']['dll_sha256'] and
            all(marker in dll for marker in (b'AR0204', b'bridge framing centered', b'bridge map target')) and
            runtime['owned_ini_keys'][CONFIG['owner']][CONFIG['section']][CONFIG['key']] == CONFIG['value'],
            'AR0204 requires the compatible shared renderer and INI owner')
    return digest


def project_ar0204_bridge(base, build, metadata, removed, gui_path):
    candidate = json.loads((RELEASE / SELECTION).read_bytes())
    require((candidate['area'], candidate['object'], candidate['component_id'], candidate['component_label'],
             candidate['selection'], candidate['destination']) ==
            (AREA, OBJECT, COMPONENT, OWNER, 'user-accepted', DESTINATION) and
            set(candidate['qa']) == {'video', 'movement', 'framing', 'exterior'} and
            set(candidate['media']) == NAMES, 'Unexpected AR0204 acceptance or media inventory')
    for proof in candidate['qa'].values():
        data = (ROOT / proof['path']).read_bytes().replace(b'\r\n', b'\n')
        qa = json.loads(data)
        require(sha_bytes(data) == proof['sha256_lf'] and (qa['area'], qa['result']) == (AREA, 'validated'),
                f"AR0204 QA differs: {proof['path']}")

    read = manifest_reader(base, metadata)
    content, release, runtime, optimization = (json.loads(read(f'{MOD}{name}.json')) for name in MANIFESTS)
    require(SCOPE not in release['content_scope'], 'AR0204 bridge already projected')
    digest = check_renderer(read, release, runtime, candidate)
    blocks, index, copies, rows = map_component(read, content, COMPONENT)
    check_terrain(read, release, candidate, rows, copies)
    require(not any(dest.startswith(DESTINATION) for _, dest in COPY.findall(''.join(blocks))),
            'AR0204 bridge already has payload paths in TP2')

    rules = [f'  MKDIR ~{DESTINATION.rstrip("/")}~\n']
    for name, record in sorted(candidate['media'].items()):
        member, dest = f'bg2hd/payload/{OWNER}/{name}', DESTINATION + name
        metadata[member] = pinned_file(record)
        rules.append(f'  COPY_LARGE ~{member}~ ~{dest}~\n')
        content['entries'].append(dict(component_id=COMPONENT, component_label=OWNER, payload_group=OWNER,
            kind='map', area=AREA, source=record['path'], source_run=Path(record['path']).parents[1].as_posix(),
            destination=dest, bytes=record['bytes'], sha256=record['sha256'], qa_status='validated', scale=4,
            model='AR0204-BridgeVideo-v1', install_order=COMPONENT, replaces_component_output=False))
    blocks[index] = blocks[index].rstrip('\n') + '\n' + ''.join(rules) + map_event_config_rules(AREA) + '\n'
    metadata[TP2] = ''.join(blocks).encode('utf-8')
    runtime['renderer']['ar0204_bridge'] = dict(component_id=COMPONENT, area=AREA, object=OBJECT,
        config_owner=CONFIG['owner'], renderer_sha256=digest,
        media_sha256={name: row['sha256'] for name, row in candidate['media'].items()})

    installer, gui = (RELEASE / INSTALLER).read_bytes(), gui_path.read_bytes()
    require(b"'ar0204_bridge'" in installer and installer in gui and
            read('bg2hd/tools/bg2hd-install-selection.ps1') in gui and read(f'{MOD}install-options.json') in gui,
            'Rebuild the GUI using the updated installer and parent selection catalog')
    metadata[INSTALLER], metadata[GUI] = installer, gui
    metadata[SHARED_CONFIG] = (RELEASE / SHARED_CONFIG).read_bytes()
    build['visual_installer'] = dict(bytes=len(gui), sha256=sha_bytes(gui))

    destinations, sizes = installed_sizes(content['entries'])
    installed = dict(destinations=destinations, by_kind=sizes, content_bytes=sum(sizes.values()))
    optimization['installed'].update(installed)
    build['installed_payload'].update(installed)
    build['content_entries'] = len(content['entries'])
    build['archive_payload_files'] = sum(name.startswith('bg2hd/payload/')
                                        for name in (set(base.namelist()) - removed) | metadata.keys())
    build['validated_in_game'] = False
    release['manifest_files'].append(SELECTION)
    release['content_scope'][SCOPE] = SELECTION
    release['blocking_conditions'].append('ar0204-bridge-packaged-install-upgrade-and-gameplay-pending')
    changelog = read('CHANGELOG.md').decode('utf-8').replace('\r\n', '\n')
    heading = f"## {build['version']} — candidat local\n\n"
    require(changelog.count(heading) == 1, 'Missing current release changelog')
    note = '- Anime le pont de l’Œil Aveugle (AR0204), avec cadrage et suspension temporaire des déplacements.\n'
    metadata['CHANGELOG.md'] = changelog.replace(heading, heading + note, 1).encode('utf-8')
    metadata[PACKAGE_SELECTION] = json_bytes(candidate)
    for name, value in zip(MANIFESTS, (content, release, runtime, optimization), strict=True):
        metadata[f'{MOD}{name}.json'] = json_bytes(value)
    build['content_manifest_sha256'] = sha_bytes(metadata[f'{MOD}content.json'])


def verify_ar0204_archive(archive):
    read = archive.read
    release = json.loads(read(f'{MOD}release.json'))
    if SCOPE not in release['content_scope']:
        return False
    require(release['content_scope'][SCOPE] == SELECTION, 'Unexpected AR0204 bridge selection')
    candidate = json.loads(read(PACKAGE_SELECTION))
    runtime = json.loads(read(f'{MOD}runtime-compatibility.json'))
    digest = check_renderer(read, release, runtime, candidate)
    blocks, index, copies, rows = map_component(read, json.loads(read(f'{MOD}content.json')), COMPONENT)
    check_terrain(read, release, candidate, rows, copies)
    media = candidate['media']
    require(set(media) == NAMES and blocks[index].count(map_event_config_rules(AREA)) == 1 and
            {dest for _, dest in COPY.findall(''.join(blocks)) if dest.startswith(DESTINATION)} ==
            {DESTINATION + name for name in media}, 'AR0204 installer ownership differs')
    for name, record in media.items():
        dest = DESTINATION + name
        data = read(copies[dest])
        require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']) ==
                (rows[dest]['bytes'], rows[dest]['sha256']), f'Wrong AR0204 media: {name}')
    event = runtime['renderer']['ar0204_bridge']
    require(event['renderer_sha256'] == digest and event['component_id'] == COMPONENT and
            event['config_owner'] == CONFIG['owner'] and
            event['media_sha256'] == {name: row['sha256'] for name, row in media.items()} and
            b'AR0204/matte.alpha' in read(SHARED_CONFIG) and read(INSTALLER) in read(GUI),
            'AR0204 renderer, media or GUI contract differs')
    return True
