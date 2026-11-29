"""Project the two accepted Spellhold transitions over the existing AR1300 package."""

import json
from pathlib import Path

from build_volume_candidate import COPY, MOD, RELEASE, ROOT, TP2, installed_sizes, json_bytes, require, sha_bytes
from project_ar1300_bridge import (
    AR1504_SCOPE, AR2806_SCOPE, AR2806_SELECTION, CONFIG, CONFIG_RULES, MEDIA, RENDERER,
    ar2806_renderer, map_blocks, map_event_config_rules,
    manifest_reader,
)


SELECTION = 'manifests/ar1504-trap-release-candidate.json'
PACKAGE_SELECTION = MOD + Path(SELECTION).name
AREA, OBJECT, COMPONENT, OWNER = 'AR1504', 'TRAP01', 3290, 'map-ar1504'
DESTINATION = MEDIA + AREA + '/'
DLL = 'bg2hd/renderer/' + RENDERER
PATCH = 'bg2hd/tools/ar1504-trap.tph'
SHARED_CONFIG = 'bg2hd/tools/bg2hd-map-events.ps1'
INSTALLER = 'bg2hd/tools/Install-BG2HD.ps1'
GUI = 'Install-BG2HD-GUI.exe'
INCLUDE = f'  INCLUDE ~{PATCH}~\n'
NAMES = {'open.mp4', 'close.mp4', 'open.wav', 'close.wav', 'open.bgra', 'closed.bgra', 'matte.alpha'}


def pinned_file(record, *, normalize_text=False):
    data = (ROOT / record['path']).read_bytes()
    if normalize_text:
        data = data.replace(b'\r\n', b'\n')
    require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']),
            f"Pinned input differs: {record['path']}")
    return data


def validate_map_contract(read, candidate, rows, copies):
    area = candidate['area']
    opening = json.loads(read(f'{MOD}map-opening-install.json'))
    variant, = (row for row in opening['variants'] if row['wed'] == area)
    contract = candidate['map_contract']
    require((variant['hdHash'], variant['wedHash'], variant['patchedHash']) ==
            (contract['TIS'], contract['WED_base'], contract['WED_fast_map']),
            f'{area} TIS / base WED / fast-map WED differs from the selected binding')
    for name, digest in (contract['pages'] | {f'{area}.TIS': contract['TIS']}).items():
        destination = f'override/{name}'
        require(rows[destination]['sha256'] == digest == sha_bytes(read(copies[destination])),
                f'{area} map plate differs: {name}')


def project_ar1504_trap(base, build, metadata, removed, gui_path):
    candidate = json.loads((RELEASE / SELECTION).read_bytes())
    qa = json.loads(pinned_file(candidate['qa'], normalize_text=True))
    production = json.loads(pinned_file(candidate['production'], normalize_text=True))
    renderer = candidate['renderer']
    require(candidate['selection'] == 'user-accepted' and candidate['component_id'] == COMPONENT
            and candidate['destination'] == DESTINATION
            and (qa['area'], qa['object'], qa['result']) == (AREA, OBJECT, 'validated')
            and qa['installation_receipt']['dll_sha256'].upper() == renderer['sha256'],
            'AR1504 user acceptance differs')
    require(set(candidate['media']) == NAMES and
            {name: ref['sha256'].lower() for name, ref in candidate['media'].items()} == production['assets'] and
            candidate['game_patch']['stock_sha256'].lower() == production['script']['stock_sha256'] and
            candidate['game_patch']['expected_vanilla_result_sha256'].lower() == production['script']['sha256'],
            'AR1504 release pins differ from the validated production')
    intermediate = renderer['intermediate_qa']
    rift = json.loads((RELEASE / intermediate['manifest']).read_bytes())['renderer']
    require(rift['parent_sha256'] == renderer['parent_sha256'] and
            rift['sha256'] == intermediate['sha256'] == sha_bytes((ROOT / rift['path']).read_bytes()),
            'AR1504 renderer lineage differs from the validated AR0204 intermediate')

    read = manifest_reader(base, metadata)
    names = ('content', 'release', 'runtime-compatibility', 'renderer-bundle',
             'release-reconciliation', 'optimization-release')
    content, release, runtime, bundle, reconciliation, optimization = (
        json.loads(read(f'{MOD}{name}.json')) for name in names)
    require(build['version'] == '0.1.0-alpha.20' and AR1504_SCOPE not in release['content_scope'],
            'Select an alpha.20 parent without the AR1504 projection')
    shader_values = runtime['owned_ini_keys'][CONFIG['owner']][CONFIG['section']]
    require(shader_values[CONFIG['key']] == CONFIG['value'] and
            sum(CONFIG['key'] in sections.get(CONFIG['section'], {})
                for sections in runtime['owned_ini_keys'].values()) == 1,
            'Expected the existing sole INI owner')

    tp2 = read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    blocks, index = map_blocks(tp2, COMPONENT)
    block = blocks[index]
    copies = {dest: member for member, dest in COPY.findall(block)}
    rows = {row['destination']: row for row in content['entries'] if row['component_id'] == COMPONENT}
    require(rows.keys() == copies.keys() and INCLUDE not in block and
            not any(dest.startswith(DESTINATION) for _, dest in COPY.findall(tp2)),
            'Unexpected pre-existing AR1504 projection')
    validate_map_contract(read, candidate, rows, copies)

    rules = [f'  MKDIR ~{DESTINATION.rstrip("/")}~\n']
    for name, ref in candidate['media'].items():
        member = f'bg2hd/payload/{OWNER}/{name}'
        destination = DESTINATION + name
        metadata[member] = pinned_file(ref)
        rules.append(f'  COPY_LARGE ~{member}~ ~{destination}~\n')
        content['entries'].append(dict(
            component_id=COMPONENT, component_label=OWNER, payload_group=OWNER, kind='map', area=AREA,
            source=ref['path'], source_run=Path(ref['path']).parents[1].as_posix(),
            destination=destination, bytes=ref['bytes'], sha256=ref['sha256'], qa_status='validated',
            scale=4, model='AR1504-TrapVideo-v1', install_order=COMPONENT, replaces_component_output=False))
    blocks[index] = block.rstrip('\n') + '\n' + ''.join(rules) + INCLUDE + map_event_config_rules(AREA) + '\n'
    tp2 = ''.join(blocks)
    require(tp2.count(CONFIG_RULES) == 1, 'Expected exactly one legacy AR1300 configuration hook')
    tp2 = tp2.replace(CONFIG_RULES, map_event_config_rules('AR1300'))
    metadata[TP2] = tp2.encode('utf-8')
    metadata[PATCH] = pinned_file(candidate['game_patch']['patch'], normalize_text=True)
    metadata[SHARED_CONFIG] = (RELEASE / SHARED_CONFIG).read_bytes()

    dll = pinned_file(renderer)
    contract = runtime['renderer']
    water = contract['map_water_runtime']
    require(water['build_contract'].encode('ascii') in dll and b'AR1504 TRAP01 ground overlay hook installed' in dll
            and b'EnableProjectileMotionPrototype' in dll and b'uPregraded' in dll,
            'AR1504 renderer lacks an inherited contract')
    renderer_entry, = (file for file in bundle['files'] if file['path'] == RENDERER)
    require(renderer_entry['sha256'] == sha_bytes(read(DLL)) == renderer['parent_sha256'],
            'AR1504 renderer requires requalification on a different package parent')
    digest = renderer['sha256']
    renderer_entry.update(bytes=renderer['bytes'], sha256=digest)
    metadata[DLL] = dll
    contract['ar1300_bridge']['renderer_sha256'] = digest
    contract['ar1504_trap'] = dict(
        component_id=COMPONENT, area=AREA, object=OBJECT, config_owner=CONFIG['owner'],
        renderer_sha256=digest, media_sha256={name: ref['sha256'] for name, ref in candidate['media'].items()})
    contract['active_development_install'].update(path=RENDERER, bytes=renderer['bytes'],
                                                  sha256=digest, qa_evidence=SELECTION)
    contract['reproducible_source_build'].update(output_bytes=renderer['bytes'], output_sha256=digest,
        build_status='Validated AR1504 renderer with AR1300, AR0204 and the embedded Route 2 registry.')
    reconciliation['renderer'].update(sha256=digest, source=renderer['path'])
    evidence = json_bytes(reconciliation)
    water['dll_sha256'] = digest
    water['evidence'].update(bytes=len(evidence), sha256=sha_bytes(evidence))

    installer = (RELEASE / INSTALLER).read_bytes()
    gui = gui_path.read_bytes()
    require(b'Update-BG2HDAR1504Trap' in installer and installer in gui and
            read('bg2hd/tools/bg2hd-install-selection.ps1') in gui and read(f'{MOD}install-options.json') in gui,
            'Rebuild the GUI with the current install script and the parent selection catalog')
    metadata[INSTALLER] = installer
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
    release['manifest_files'].append(SELECTION)
    release['content_scope'][AR1504_SCOPE] = SELECTION
    release['blocking_conditions'].append('ar1504-trap-packaged-install-upgrade-and-gameplay-pending')

    changelog = read('CHANGELOG.md').decode('utf-8').replace('\r\n', '\n')
    heading = f"## {build['version']} — candidat local\n\n"
    require(changelog.count(heading) == 1, 'Missing current release changelog')
    note = '- Anime la fermeture et l’ouverture du mur piégé de Spellhold (AR1504).\n'
    metadata['CHANGELOG.md'] = changelog.replace(heading, heading + note, 1).encode('utf-8')

    metadata[PACKAGE_SELECTION] = json_bytes(candidate)
    for name, value in zip(names, (content, release, runtime, bundle, reconciliation, optimization)):
        metadata[f'{MOD}{name}.json'] = json_bytes(value)
    build['content_manifest_sha256'] = sha_bytes(metadata[f'{MOD}content.json'])


def verify_ar1504_archive(archive):
    read = archive.read
    release = json.loads(read(f'{MOD}release.json'))
    if AR1504_SCOPE not in release['content_scope']:
        return False
    require(release['content_scope'][AR1504_SCOPE] == SELECTION, 'Unexpected AR1504 release selection')
    candidate = json.loads(read(PACKAGE_SELECTION))
    tp2 = read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    blocks, index = map_blocks(tp2, COMPONENT)
    block = blocks[index]
    copies = {dest: member for member, dest in COPY.findall(block)}
    content = json.loads(read(f'{MOD}content.json'))
    rows = {row['destination']: row for row in content['entries'] if row['component_id'] == COMPONENT}
    require(rows.keys() == copies.keys() and block.count(map_event_config_rules(AREA)) == 1 and
            block.count(INCLUDE) == tp2.count(INCLUDE) == 1 and
            sorted(dest for _, dest in COPY.findall(tp2) if dest.startswith(DESTINATION)) ==
            sorted(DESTINATION + name for name in NAMES) and
            not any(dest.lower() == 'override/ar1504.bcs' for _, dest in COPY.findall(tp2)),
            'AR1504 installer ownership differs')
    validate_map_contract(read, candidate, rows, copies)
    for name, record in candidate['media'].items():
        dest = DESTINATION + name
        data = read(copies[dest])
        require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']) ==
                (rows[dest]['bytes'], rows[dest]['sha256']), f'Wrong AR1504 media: {name}')
    require(sha_bytes(read(PATCH)) == candidate['game_patch']['patch']['sha256'] and
            b'BRIDGE01-pregraded-2048.alpha' in read(SHARED_CONFIG) and read(INSTALLER) in read(GUI),
            'Wrong AR1504 patch, activation or installer')
    runtime = json.loads(read(f'{MOD}runtime-compatibility.json'))
    renderer = runtime['renderer']
    digest = candidate['renderer']['sha256']
    if AR2806_SCOPE in release['content_scope']:
        vine = json.loads(read(MOD + Path(AR2806_SELECTION).name))
        require(vine['renderer']['parent_sha256'] == digest, 'Unexpected AR2806 renderer lineage')
        digest = ar2806_renderer(read, release, vine)['sha256']
    require(sha_bytes(read(DLL)) == digest ==
            renderer['ar1504_trap']['renderer_sha256'] == renderer['ar1300_bridge']['renderer_sha256'] ==
            renderer['map_water_runtime']['dll_sha256'] and
            renderer['ar1504_trap']['config_owner'] == CONFIG['owner'],
            'AR1504 shared renderer or INI contract differs')
    return True
