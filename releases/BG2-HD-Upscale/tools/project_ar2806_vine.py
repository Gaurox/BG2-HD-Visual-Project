"""Project the accepted Tree of Life animations over the Spellhold package."""

import json
from pathlib import Path

from build_volume_candidate import COPY, MOD, RELEASE, TP2, installed_sizes, json_bytes, require, sha_bytes
from project_ar1300_bridge import (
    AR1504_SCOPE, AR2806_SCOPE, AR2806_SELECTION, AR2806_PARASITES_SCOPE, AR2806_PARASITES_SELECTION,
    CONFIG, MEDIA, RENDERER, ar2806_renderer, manifest_reader, map_blocks, map_event_config_rules,
)
from project_ar1504_trap import GUI, INSTALLER, SHARED_CONFIG, pinned_file, validate_map_contract


AREA, OBJECT, COMPONENT, OWNER = 'AR2806', 'VINE 3', 2900, 'map-ar2806'
SELECTION = AR2806_SELECTION
PACKAGE_SELECTION = MOD + Path(SELECTION).name
PACKAGE_PARASITES = MOD + Path(AR2806_PARASITES_SELECTION).name
DESTINATION = MEDIA + AREA + '/'
DLL = 'bg2hd/renderer/' + RENDERER
NAMES = {'open.mp4', 'open.wav', 'open.bgra', 'closed.bgra', 'matte.alpha'}
PARASITE_NAMES = {f'CREAT{i}/{stem}.{ext}' for i in (1, 2, 3)
                  for stem in ('idle', 'death') for ext in ('bc1', 'pcm')}


def parasite_media(candidate, vine, read, rows, copies):
    require(candidate['selection'] == 'user-accepted' and candidate['component_id'] == COMPONENT and
            candidate['destination'] == DESTINATION and set(candidate['media']) == PARASITE_NAMES and
            candidate['map'][f'{AREA}.WED'] == vine['map_contract']['WED_fast_map'] and
            candidate['map'][f'{AREA}.TIS'] == vine['map_contract']['TIS'],
            'AR2806 parasite selection or map binding differs')
    for name, digest in candidate['map'].items():
        if name == f'{AREA}.WED':
            continue  # The fast-map WED and base WED are checked by validate_map_contract.
        dest = f'override/{name}'
        require(rows[dest]['sha256'] == digest == sha_bytes(read(copies[dest])),
                f'AR2806 parasite terrain differs: {name}')
    return candidate['media']


def project_ar2806_vine(base, build, metadata, removed, gui_path, *, include_parasites=False):
    candidate = json.loads((RELEASE / SELECTION).read_bytes())
    qa = json.loads(pinned_file(candidate['qa'], normalize_text=True))
    production = json.loads(pinned_file(candidate['production'], normalize_text=True))
    vine_renderer = candidate['renderer']
    require(candidate['selection'] == 'user-accepted' and candidate['component_id'] == COMPONENT
            and candidate['destination'] == DESTINATION
            and (qa['area'], qa['object'], qa['result']) == (AREA, OBJECT, 'validated')
            and qa['installation_receipt']['dll_sha256'] == vine_renderer['sha256'],
            'AR2806 acceptance differs from the candidate')
    require(set(candidate['media']) == NAMES and
            {name: ref['sha256'].lower() for name, ref in candidate['media'].items()} == production['assets'],
            'AR2806 media differs from accepted production')
    map_contract = candidate['map_contract']
    require({f'{AREA}.TIS': map_contract['TIS'], f'{AREA}.WED': map_contract['WED_fast_map'],
             **map_contract['pages']} == {name: digest.upper() for name, digest in production['map'].items()},
            'AR2806 terrain differs from accepted production')
    read = manifest_reader(base, metadata)
    manifest_names = ('content', 'release', 'runtime-compatibility', 'renderer-bundle',
                      'release-reconciliation', 'optimization-release')
    content, release, runtime, bundle, reconciliation, optimization = (
        json.loads(read(f'{MOD}{name}.json')) for name in manifest_names)
    require(release['content_scope'].get(AR1504_SCOPE) == vine_renderer['parent_candidate'] and
            AR2806_SCOPE not in release['content_scope'], 'Select a Spellhold parent without AR2806')
    parent = json.loads(read(MOD + Path(vine_renderer['parent_candidate']).name))
    require(parent['renderer']['sha256'] == vine_renderer['parent_sha256'],
            'AR2806 renderer lineage differs from the accepted Spellhold parent')
    require(runtime['owned_ini_keys'][CONFIG['owner']][CONFIG['section']][CONFIG['key']] == CONFIG['value'],
            'AR2806 requires the shared map-event INI owner')

    tp2 = read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    blocks, index = map_blocks(tp2, COMPONENT)
    copies = {dest: member for member, dest in COPY.findall(blocks[index])}
    rows = {row['destination']: row for row in content['entries'] if row['component_id'] == COMPONENT}
    require(rows.keys() == copies.keys() and
            not any(dest.startswith(DESTINATION) for _, dest in COPY.findall(tp2)),
            'Unexpected pre-existing AR2806 projection')
    validate_map_contract(read, candidate, rows, copies)

    media = dict(candidate['media'])
    renderer = vine_renderer
    if include_parasites:
        parasites = json.loads((RELEASE / AR2806_PARASITES_SELECTION).read_bytes())
        media.update(parasite_media(parasites, candidate, read, rows, copies))
        require(set(parasites['evidence']) == {'idle', 'death_p1', 'death_p2_p3'},
                'Incomplete AR2806 parasite QA evidence')
        decisions = {}
        for label, evidence in parasites['evidence'].items():
            decision = json.loads(pinned_file(evidence['qa'], normalize_text=True))
            decisions[label] = decision
            production_bytes = pinned_file(evidence['production'], normalize_text=True)
            require(decision['area'] == AREA and decision['result'] == 'validated' and
                    decision['production'] == Path(evidence['production']['path']).parent.as_posix(),
                    'Unvalidated AR2806 parasite production')
            data = json.loads(production_bytes)
            records = data.get('parasites', {'CREAT1': data})
            for name, record in records.items():
                require({f'{name}/{key}': value.upper() for key, value in record['assets'].items()} ==
                        {key: ref['sha256'] for key, ref in parasites['media'].items()
                         if key.startswith(f'{name}/{data["kind"]}.')},
                        f'AR2806 parasite media differs from production: {name}')
        renderer = parasites['renderer']
        require(renderer['parent_candidate'] == SELECTION and renderer['parent_sha256'] == vine_renderer['sha256']
                and renderer['sha256'].lower() == decisions['death_p2_p3']['installation_receipt']['dll_sha256'],
                'AR2806 parasite renderer differs from the validated build')
        metadata[PACKAGE_PARASITES] = json_bytes(parasites)
        release['manifest_files'].append(AR2806_PARASITES_SELECTION)
        release['content_scope'][AR2806_PARASITES_SCOPE] = AR2806_PARASITES_SELECTION
        release['blocking_conditions'].append('ar2806-parasites-packaged-install-upgrade-and-gameplay-pending')

    rules = [f'  MKDIR ~{DESTINATION.rstrip("/")}~\n']
    if include_parasites:
        rules.extend(f'  MKDIR ~{DESTINATION}CREAT{i}~\n' for i in (1, 2, 3))
    for name, ref in media.items():
        member = f'bg2hd/payload/{OWNER}/{name}'
        destination = DESTINATION + name
        metadata[member] = pinned_file(ref)
        rules.append(f'  COPY_LARGE ~{member}~ ~{destination}~\n')
        content['entries'].append(dict(
            component_id=COMPONENT, component_label=OWNER, payload_group=OWNER, kind='map', area=AREA,
            source=ref['path'], source_run=ref.get('run', Path(ref['path']).parents[1].as_posix()),
            destination=destination, bytes=ref['bytes'], sha256=ref['sha256'], qa_status='validated',
            scale=4, model='AR2806-ParasitesVideo-v1' if '/' in name else 'AR2806-Vine3Video-v1',
            install_order=COMPONENT, replaces_component_output=False))
    blocks[index] = blocks[index].rstrip('\n') + '\n' + ''.join(rules) + map_event_config_rules(AREA) + '\n'
    metadata[TP2] = ''.join(blocks).encode('utf-8')

    dll = pinned_file(renderer)
    contract = runtime['renderer']
    water = contract['map_water_runtime']
    require(water['build_contract'] == renderer['route2_build_contract'] and
            water['build_contract'].encode('ascii') in dll and
            b'AR2806 VINE 3 native tile deferral and floating text hooks installed' in dll and
            (not include_parasites or all(name in dll for name in ('death.bc1'.encode('utf-16le'),
                                                                  'idle.bc1'.encode('utf-16le')))),
            'AR2806 renderer lacks the validated runtime contracts')
    renderer_entry, = (file for file in bundle['files'] if file['path'] == RENDERER)
    require(renderer_entry['sha256'] == sha_bytes(read(DLL)) == vine_renderer['parent_sha256'],
            'AR2806 renderer requires the accepted package parent')
    digest = renderer['sha256']
    renderer_entry.update(bytes=renderer['bytes'], sha256=digest)
    metadata[DLL] = dll
    for key in ('ar1300_bridge', 'ar1504_trap'):
        contract[key]['renderer_sha256'] = digest
    contract['ar2806_vine'] = dict(
        component_id=COMPONENT, area=AREA, object=OBJECT, config_owner=CONFIG['owner'],
        renderer_sha256=digest, media_sha256={name: ref['sha256'] for name, ref in media.items()})
    contract['active_development_install'].update(path=RENDERER, bytes=renderer['bytes'],
                                                  sha256=digest,
                                                  qa_evidence=AR2806_PARASITES_SELECTION if include_parasites else SELECTION)
    contract['reproducible_source_build'].update(output_bytes=renderer['bytes'], output_sha256=digest,
        build_status='Validated AR2806 renderer with inherited map events and Route 2 registry.')
    reconciliation['renderer'].update(sha256=digest, source=renderer['path'])
    evidence = json_bytes(reconciliation)
    water['dll_sha256'] = digest
    water['evidence'].update(bytes=len(evidence), sha256=sha_bytes(evidence))

    installer = (RELEASE / INSTALLER).read_bytes()
    gui = gui_path.read_bytes()
    require(b'Update-BG2HDAR2806Vine' in installer and installer in gui and
            read('bg2hd/tools/bg2hd-install-selection.ps1') in gui and read(f'{MOD}install-options.json') in gui,
            'Rebuild the GUI with the current install script and the parent selection catalog')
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
    release['manifest_files'].append(SELECTION)
    release['content_scope'][AR2806_SCOPE] = SELECTION
    release['blocking_conditions'].append('ar2806-vine-packaged-install-upgrade-and-gameplay-pending')
    changelog = read('CHANGELOG.md').decode('utf-8').replace('\r\n', '\n')
    heading = f"## {build['version']} — candidat local\n\n"
    require(changelog.count(heading) == 1, 'Missing current release changelog')
    note = '- Anime la croissance de la branche-pont de l’Arbre de Vie (AR2806).\n'
    if include_parasites:
        note += '- Anime les trois parasites de l’Arbre de Vie en attente et à leur mort, avec son de proximité.\n'
    metadata['CHANGELOG.md'] = changelog.replace(heading, heading + note, 1).encode('utf-8')
    metadata[PACKAGE_SELECTION] = json_bytes(candidate)
    for name, value in zip(manifest_names, (content, release, runtime, bundle, reconciliation, optimization)):
        metadata[f'{MOD}{name}.json'] = json_bytes(value)
    build['content_manifest_sha256'] = sha_bytes(metadata[f'{MOD}content.json'])


def verify_ar2806_archive(archive):
    read = archive.read
    release = json.loads(read(f'{MOD}release.json'))
    if AR2806_SCOPE not in release['content_scope']:
        return False
    require(release['content_scope'][AR2806_SCOPE] == SELECTION, 'Unexpected AR2806 release selection')
    candidate = json.loads(read(PACKAGE_SELECTION))
    tp2 = read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    blocks, index = map_blocks(tp2, COMPONENT)
    copies = {dest: member for member, dest in COPY.findall(blocks[index])}
    content = json.loads(read(f'{MOD}content.json'))
    rows = {row['destination']: row for row in content['entries'] if row['component_id'] == COMPONENT}
    media = dict(candidate['media'])
    if AR2806_PARASITES_SCOPE in release['content_scope']:
        media.update(parasite_media(json.loads(read(PACKAGE_PARASITES)), candidate, read, rows, copies))
    require(rows.keys() == copies.keys() and blocks[index].count(map_event_config_rules(AREA)) == 1 and
            sorted(dest for _, dest in COPY.findall(tp2) if dest.startswith(DESTINATION)) ==
            sorted(DESTINATION + name for name in media), 'AR2806 installer ownership differs')
    validate_map_contract(read, candidate, rows, copies)
    for name, record in media.items():
        dest = DESTINATION + name
        data = read(copies[dest])
        require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']) ==
                (rows[dest]['bytes'], rows[dest]['sha256']), f'Wrong AR2806 media: {name}')
    runtime = json.loads(read(f'{MOD}runtime-compatibility.json'))['renderer']
    vine = runtime['ar2806_vine']
    require(sha_bytes(read(DLL)) == ar2806_renderer(read, release, candidate)['sha256'] == vine['renderer_sha256'] ==
            runtime['ar1504_trap']['renderer_sha256'] == runtime['ar1300_bridge']['renderer_sha256'] ==
            runtime['map_water_runtime']['dll_sha256'] and vine['config_owner'] == CONFIG['owner'] and
            vine['media_sha256'] == {name: row['sha256'] for name, row in media.items()} and
            b'AR2806/matte.alpha' in read(SHARED_CONFIG) and read(INSTALLER) in read(GUI),
            'AR2806 shared renderer, media or installer differs')
    return True
