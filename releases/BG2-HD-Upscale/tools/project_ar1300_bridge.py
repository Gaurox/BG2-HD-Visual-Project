"""Pack the validated AR1300 drawbridge with the AR1300 HD map component."""

# Next release (2026-12-12): SELECTION below still pins the v1 candidate. Switch to
# manifests/ar1300-bridge-release-candidate-v2.json (v5 media, night tint renderer) and
# add manifests/ar1304-bridge-release-candidate.json: component 1360 must install the same
# media and INI key when 1200 is absent, removal only when both are uninstalled.
# Tasks: docs/historique/REVISIONS_ALPHA20_BETA2.md#prochaine-release-après-r5 (AR1300 / AR1304 items).

import json
from pathlib import Path
import re

from build_volume_candidate import COPY, MOD, RELEASE, ROOT, TP2, installed_sizes, json_bytes, require, sha_bytes
from project_ar0516_sphinct import version_order


SELECTION = 'manifests/ar1300-bridge-release-candidate.json'
PACKAGE_SELECTION = MOD + Path(SELECTION).name
SCOPE = 'required_ar1300_bridge_candidate'
COMPONENT = 1200
OWNER = 'map-ar1300'
MATTE = 'BRIDGE01-pregraded-2048.alpha'
MEDIA = 'iee-assets/bridge-transition/'
RDO = '+PVRZ-RDO-T32'
RENDERER = 'InfinityEngine-Enhancer.dll'
CONFIG_SCRIPT = 'bg2hd/tools/bg2hd-config.ps1'
INSTALL_SCRIPT = 'bg2hd/tools/Install-BG2HD.ps1'
CONFIG = {'owner': OWNER, 'section': 'Shaders', 'key': 'EnableBridgeTransitionPreview', 'value': 'true'}
CONFIG_COMMAND = ('powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass '
                  '-File bg2hd/tools/bg2hd-config.ps1')
CONFIG_STATE = f'-GameRoot . -Owner {OWNER} -StatePath bg2hd/state/renderer-config-{OWNER}.json'
CONFIG_RULES = (
    f'  AT_NOW bridge_config_result ~{CONFIG_COMMAND} -Action Apply {CONFIG_STATE}~\n'
    '  ACTION_IF bridge_config_result != 0 THEN BEGIN FAIL @19 END\n'
    f'  AT_UNINSTALL ~{CONFIG_COMMAND} -Action Restore {CONFIG_STATE}~\n'
)
AR1504_SCOPE = 'required_ar1504_trap_candidate'
AR2806_SCOPE = 'required_ar2806_vine_candidate'
AR2806_SELECTION = 'manifests/ar2806-vine3-release-candidate.json'
AR2806_PARASITES_SCOPE = 'required_ar2806_parasites_candidate'
AR2806_PARASITES_SELECTION = 'manifests/ar2806-parasites-release-candidate.json'
AR3017_SCOPE = 'required_ar3017_glass_candidate'
AR3017_SELECTION = 'manifests/ar3017-glass-release-candidate.json'
AR2800_SCOPE = 'required_ar2800_gate02_candidate'
AR2800_SELECTION = 'manifests/ar2800-gate02-release-candidate.json'
AR2100_SCOPE = 'required_ar2100_shaft_candidate'
AR2100_SELECTION = 'manifests/ar2100-shaft-release-candidate.json'
AR1512_SCOPE = 'required_ar1512_trap_candidate'
AR1512_SELECTION = 'manifests/ar1512-trap-release-candidate.json'
AR1514_SCOPE = 'required_ar1514_trap_candidate'
AR1514_SELECTION = 'manifests/ar1514-trap-release-candidate.json'
AR3021_SCOPE = 'required_ar3021_eggs_candidate'
AR3021_SELECTION = 'manifests/ar3021-eggs-release-candidate.json'
AR2900_SCOPE = 'required_ar2900_eyes_candidate'
AR2900_SELECTION = 'manifests/ar2900-eyes-release-candidate.json'


def ar2806_renderer(read, release, vine):
    renderer = vine['renderer']
    selection = release['content_scope'].get(AR2806_PARASITES_SCOPE)
    if selection is None:
        return renderer
    require(selection == AR2806_PARASITES_SELECTION, 'Unexpected AR2806 parasite selection')
    parasites = json.loads(read(MOD + Path(selection).name))
    require(parasites['renderer']['parent_sha256'] == renderer['sha256'] and
            parasites['renderer']['parent_candidate'] == AR2806_SELECTION,
            'Unexpected AR2806 parasite renderer lineage')
    renderer = parasites['renderer']
    glass_selection = release['content_scope'].get(AR3017_SCOPE)
    if glass_selection is None:
        return renderer
    require(glass_selection == AR3017_SELECTION, 'Unexpected AR3017 glass selection')
    glass = json.loads(read(MOD + Path(glass_selection).name))['renderer']
    require(glass['parent_sha256'] == renderer['sha256'] and glass['parent_candidate'] == selection,
            'Unexpected AR3017 glass renderer lineage')
    gate_selection = release['content_scope'].get(AR2800_SCOPE)
    if gate_selection is None:
        return glass
    require(gate_selection == AR2800_SELECTION, 'Unexpected AR2800 gate selection')
    gate = json.loads(read(MOD + Path(gate_selection).name))['renderer']
    require(gate['parent_sha256'] == glass['sha256'] and gate['parent_candidate'] == glass_selection,
            'Unexpected AR2800 gate renderer lineage')
    shaft_selection = release['content_scope'].get(AR2100_SCOPE)
    if shaft_selection is None:
        return gate
    require(shaft_selection == AR2100_SELECTION, 'Unexpected AR2100 shaft selection')
    shaft = json.loads(read(MOD + Path(shaft_selection).name))['renderer']
    require(shaft['parent_sha256'] == gate['sha256'] and shaft['parent_candidate'] == gate_selection,
            'Unexpected AR2100 shaft renderer lineage')
    trap_selection = release['content_scope'].get(AR1512_SCOPE)
    if trap_selection is None:
        return shaft
    require(trap_selection == AR1512_SELECTION, 'Unexpected AR1512 trap selection')
    trap = json.loads(read(MOD + Path(trap_selection).name))['renderer']
    require(trap['parent_sha256'] == shaft['sha256'] and trap['parent_candidate'] == shaft_selection,
            'Unexpected AR1512 trap renderer lineage')
    wall_selection = release['content_scope'].get(AR1514_SCOPE)
    if wall_selection is None:
        return trap
    require(wall_selection == AR1514_SELECTION, 'Unexpected AR1514 trap selection')
    wall = json.loads(read(MOD + Path(wall_selection).name))['renderer']
    require(wall['parent_sha256'] == trap['sha256'] and wall['parent_candidate'] == trap_selection,
            'Unexpected AR1514 trap renderer lineage')
    egg_selection = release['content_scope'].get(AR3021_SCOPE)
    if egg_selection is None:
        return wall
    require(egg_selection == AR3021_SELECTION, 'Unexpected AR3021 capsule selection')
    eggs = json.loads(read(MOD + Path(egg_selection).name))['renderer']
    require(eggs['parent_sha256'] == wall['sha256'] and eggs['parent_candidate'] == wall_selection,
            'Unexpected AR3021 capsule renderer lineage')
    eyes_selection = release['content_scope'].get(AR2900_SCOPE)
    if eyes_selection is None:
        return eggs
    require(eyes_selection == AR2900_SELECTION, 'Unexpected AR2900 eye selection')
    eyes = json.loads(read(MOD + Path(eyes_selection).name))['renderer']
    require(eyes['parent_sha256'] == eggs['sha256'] and eyes['parent_candidate'] == egg_selection,
            'Unexpected AR2900 eye renderer lineage')
    return eyes


def map_event_config_rules(area):
    command = CONFIG_COMMAND.replace('bg2hd-config.ps1', 'bg2hd-map-events.ps1')
    return (f'  AT_NOW bridge_config_result ~{command} -Action Apply -Area {area}~\n'
            '  ACTION_IF bridge_config_result != 0 THEN BEGIN FAIL @19 END\n'
            f'  AT_UNINSTALL ~{command} -Action Restore -Area {area}~\n')


def manifest_reader(base, metadata):
    def read(path):
        return metadata[path] if path in metadata else base.read(path)
    return read


def map_blocks(text, component):
    blocks = re.split(r'(?m)(?=^BEGIN )', text)
    index, = (i for i, block in enumerate(blocks)
              if re.search(rf'(?m)^  DESIGNATED {component}$', block))
    return blocks, index


def pinned_file(record):
    data = (ROOT / record['path']).read_bytes()
    require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']),
            f"AR1300 source differs: {record['path']}")
    return data


def add_config_owner(data):
    if b"'map-ar1300'" in data:
        return data
    owner = b"'icons-item-ground-x2')] [string]$Owner"
    missing_state = b"if(-not(Test-Path -LiteralPath $StatePath)){throw 'Etat renderer absent.'}"
    require(data.count(owner) == data.count(missing_state) == 1, 'Unexpected parent INI installer')
    newline = b'\r\n' if b'\r\n' in data else b'\n'
    restore = newline.join((
        b'if(-not(Test-Path -LiteralPath $StatePath)){',
        b'    # WeiDU can run the current uninstall hook for an AR1300 installed before it owned any INI key.',
        b"    if ($Owner -eq 'map-ar1300') { exit 0 }",
        b"    throw 'Etat renderer absent.'",
        b'}',
    ))
    return data.replace(owner, owner.replace(b"')]", b"', 'map-ar1300')]")).replace(missing_state, restore)


def project_ar1300_bridge(base, build, metadata, removed, expected):
    candidate = json.loads((RELEASE / SELECTION).read_bytes())
    if version_order(build['version']) <= version_order(candidate['after_version']):
        return
    qa_data = (ROOT / candidate['qa']['path']).read_bytes().replace(b'\r\n', b'\n')
    require(sha_bytes(qa_data) == candidate['qa']['sha256'], 'AR1300 user evidence differs')
    qa = json.loads(qa_data)
    require(candidate['selection'] == 'user-accepted' and
            (qa['area'], qa['object'], qa['result']) == ('AR1300', 'BRIDGE01', 'validated') and
            candidate['component_id'] == COMPONENT and candidate['config'] == CONFIG,
            'Missing AR1300 v2 user approval')
    qa_runtime = qa['installation_receipt']['runtime_sha256']
    require({name: ref['sha256'] for name, ref in candidate['media'].items()} ==
            qa['production']['media_sha256'] and
            all(qa_runtime[f'override/{name}'] == ref['sha256'] for name, ref in candidate['pages'].items()) and
            candidate['renderer']['sha256'] == qa_runtime[RENDERER], 'AR1300 pins differ from user QA')

    read = manifest_reader(base, metadata)
    content, layout, release, optimization, bundle, compatibility, reconciliation, map_opening = (
        json.loads(read(f'{MOD}{name}.json')) for name in
        ('content', 'payload-layout', 'release', 'optimization-release', 'renderer-bundle',
         'runtime-compatibility', 'release-reconciliation', 'map-opening-install')
    )
    variant, = (row for row in map_opening['variants'] if row['wed'] == 'AR1300')
    require(candidate['map_contract'] == {'WED': variant['patchedHash'], 'TIS': variant['hdHash']} ==
            {ext: qa_runtime[f'override/AR1300.{ext}'] for ext in ('WED', 'TIS')},
            'AR1300 WED/TIS binding differs from Steam dev')

    script = read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    blocks, position = map_blocks(script, COMPONENT)
    block = blocks[position]
    copies = {dest: member for member, dest in COPY.findall(block)}
    rows = {row['destination']: row for row in content['entries'] if row['component_id'] == COMPONENT}
    require(rows.keys() == copies.keys() and rows['override/AR1300.TIS']['sha256'] == variant['hdHash'],
            'AR1300 installation paths differ from content')
    optimized_inputs = set()
    changed_pages = 0
    obsolete = set()
    for name, record in candidate['pages'].items():
        dest = f'override/{name}'
        row = rows[dest]
        previous = copies[dest]
        require(row['sha256'] in (record['parent_sha256'], record['sha256']) and
                layout['map_copy_sources'][f'{COMPONENT}/{dest}'] == previous and
                sha_bytes(read(previous)) == row['sha256'], f'Unexpected parent AR1300 page: {name}')
        if row['model'].endswith(RDO):
            optimized_inputs.add(Path(row['source']).stem)
            row['model'] = row['model'].removesuffix(RDO)
            changed_pages += 1
        member = f"bg2hd/payload/map-shared-pages/{record['sha256']}.PVRZ"
        metadata[member] = pinned_file(record)
        obsolete.add(previous)
        layout['map_copy_sources'][f'{COMPONENT}/{dest}'] = member
        block = block.replace(f'~{previous}~ ~{dest}~', f'~{member}~ ~{dest}~', 1)
        row.update(source=record['path'], source_run=Path(record['path']).parent.as_posix(),
                   bytes=record['bytes'], sha256=record['sha256'])

    media_rules = []
    for name, record in candidate['media'].items():
        member = f'bg2hd/payload/{OWNER}/{name}'
        dest = f'{MEDIA}{name}'
        metadata[member] = pinned_file(record)
        if dest in rows:
            require(copies[dest] == member and rows[dest]['sha256'] == record['sha256'],
                    f'Existing AR1300 media differs: {dest}')
            continue
        media_rules.append(f'  COPY_LARGE ~{member}~ ~{dest}~\n')
        content['entries'].append(dict(component_id=COMPONENT, component_label=OWNER,
                                       payload_group=OWNER, kind='map', area='AR1300',
                                       source=record['path'], source_run=Path(record['path']).parent.as_posix(),
                                       destination=dest, bytes=record['bytes'], sha256=record['sha256'],
                                       qa_status='validated', scale=4, model='AR1300-BridgeVideo-v2',
                                       install_order=COMPONENT, replaces_component_output=False))
    if media_rules:
        require(len(media_rules) == len(candidate['media']) and CONFIG_RULES not in block,
                'Partial AR1300 media component')
        block = block.rstrip('\n') + f'\n  MKDIR ~{MEDIA.rstrip("/")}~\n' + ''.join(media_rules) + CONFIG_RULES + '\n'
    require(block.count(CONFIG_RULES) == 1, 'AR1300 config owner is absent or repeated')
    blocks[position] = block
    script = ''.join(blocks)
    obsolete -= {member for member, _ in COPY.findall(script)}
    for member in obsolete:
        expected.pop(member, None)
        metadata.pop(member, None)
    removed.update(obsolete)

    remaining_inputs = {Path(row['source']).stem for row in content['entries'] if row['model'].endswith(RDO)}
    optimization['maps']['changed_destinations'] -= changed_pages
    optimization['maps']['unique_inputs'] -= len(optimized_inputs - remaining_inputs)
    destinations, sizes = installed_sizes(content['entries'])
    installed = dict(destinations=destinations, by_kind=sizes, content_bytes=sum(sizes.values()))

    renderer = candidate['renderer']
    dll = pinned_file(renderer)
    runtime = compatibility['renderer']
    water = runtime['map_water_runtime']
    require(water['build_contract'].encode('ascii') in dll and
            b'EnableProjectileMotionPrototype' in dll and b'uPregraded' in dll,
            'AR1300 renderer lacks an inherited runtime contract')
    renderer_row, = (row for row in bundle['files'] if row['path'] == RENDERER)
    require(renderer_row['sha256'] in (renderer['parent_sha256'], renderer['sha256']),
            'AR1300 renderer selection requires requalification for the new parent DLL')
    renderer_row.update(bytes=renderer['bytes'], sha256=renderer['sha256'])
    metadata[f'bg2hd/renderer/{RENDERER}'] = dll
    runtime['active_development_install'].update(path=RENDERER, bytes=renderer['bytes'],
                                                  sha256=renderer['sha256'], qa_evidence=SELECTION)
    runtime['reproducible_source_build'].update(output_bytes=renderer['bytes'], output_sha256=renderer['sha256'],
        build_status='Validated AR1300 v2 renderer from workspace source with embedded Route 2 registry.')
    runtime['ar1300_bridge'] = dict(component_id=COMPONENT, area='AR1300', config_owner=OWNER,
                                    renderer_sha256=renderer['sha256'],
                                    matte_sha256=candidate['media'][MATTE]['sha256'])
    compatibility['owned_ini_keys'][OWNER] = {CONFIG['section']: {CONFIG['key']: CONFIG['value']}}
    reconciliation['renderer'].update(sha256=renderer['sha256'], source=renderer['path'])
    evidence = json_bytes(reconciliation)
    water['dll_sha256'] = renderer['sha256']
    water['evidence'].update(bytes=len(evidence), sha256=sha_bytes(evidence))
    installed['renderer_manifest_bytes'] = sum(row['bytes'] for row in bundle['files'])
    optimization['installed'].update(installed)
    build['installed_payload'].update(installed)
    build['renderer_dll_sha256'] = optimization['renderer_sha256'] = renderer['sha256']

    metadata[CONFIG_SCRIPT] = add_config_owner(read(CONFIG_SCRIPT))
    installer = read(INSTALL_SCRIPT)
    if b'function Update-BG2HDAR1300Bridge' not in installer:
        installer = (RELEASE / INSTALL_SCRIPT).read_bytes()
    require(b'function Update-BG2HDAR1300Bridge' in installer, 'Missing AR1300 installer integration')
    metadata[INSTALL_SCRIPT] = installer
    changelog = read('CHANGELOG.md').decode('utf-8')
    note, = (line for line in (RELEASE / 'CHANGELOG.md').read_text(encoding='utf-8').splitlines()
             if line.startswith('- Anime l’ouverture et la fermeture du pont-levis de de’Arnise (AR1300)'))
    if note not in changelog:
        heading = f"## {build['version']} — candidat local\n\n"
        require(heading in changelog, 'Missing current release changelog section')
        metadata['CHANGELOG.md'] = changelog.replace(heading, heading + note + '\n', 1).encode('utf-8')
    if SELECTION not in release['manifest_files']:
        release['manifest_files'].append(SELECTION)
    release['content_scope'][SCOPE] = SELECTION
    metadata.update({TP2: script.encode('utf-8'), PACKAGE_SELECTION: json_bytes(candidate),
                     f'{MOD}release-reconciliation.json': evidence})
    for name, value in (('content', content), ('payload-layout', layout), ('release', release),
                        ('optimization-release', optimization), ('runtime-compatibility', compatibility),
                        ('renderer-bundle', bundle)):
        metadata[f'{MOD}{name}.json'] = json_bytes(value)
    build['content_manifest_sha256'] = sha_bytes(metadata[f'{MOD}content.json'])
    build['content_entries'] = len(content['entries'])
    build['archive_payload_files'] = sum(name.startswith('bg2hd/payload/')
                                        for name in (set(base.namelist()) - removed) | metadata.keys())


def verify_ar1300_archive(archive):
    read = archive.read
    release = json.loads(read(f'{MOD}release.json'))
    if SCOPE not in release['content_scope']:
        return
    require(release['content_scope'][SCOPE] == SELECTION, 'Unexpected AR1300 release selection')
    candidate = json.loads(read(PACKAGE_SELECTION))
    config_rules = CONFIG_RULES
    digest = candidate['renderer']['sha256']
    if AR1504_SCOPE in release['content_scope']:
        trap = json.loads(read(f'{MOD}ar1504-trap-release-candidate.json'))
        require(trap['renderer']['parent_sha256'] == digest, 'Unexpected AR1300 renderer lineage')
        digest = trap['renderer']['sha256']
        config_rules = map_event_config_rules('AR1300')
    if AR2806_SCOPE in release['content_scope']:
        vine = json.loads(read(MOD + Path(AR2806_SELECTION).name))
        require(AR1504_SCOPE in release['content_scope'] and vine['renderer']['parent_sha256'] == digest,
                'Unexpected AR2806 renderer lineage')
        digest = ar2806_renderer(read, release, vine)['sha256']
    script = read(TP2).decode('utf-8-sig')
    blocks, position = map_blocks(script, COMPONENT)
    block = blocks[position]
    copies = {dest: member for member, dest in COPY.findall(block)}
    expected = ({f'override/{name}': ref for name, ref in candidate['pages'].items()} |
                {f'{MEDIA}{name}': ref for name, ref in candidate['media'].items()})
    content = json.loads(read(f'{MOD}content.json'))
    rows = {row['destination']: row for row in content['entries'] if row['component_id'] == COMPONENT}
    root_media = [dest for _, dest in COPY.findall(script)
                  if dest.startswith(MEDIA) and '/' not in dest[len(MEDIA):]]
    require(rows.keys() == copies.keys() and block.count(config_rules) == 1 and
            set(root_media) == {dest for dest in expected if dest.startswith(MEDIA)} and
            len(root_media) == len(candidate['media']),
            'AR1300 installer ownership differs')
    for dest, record in expected.items():
        data = read(copies[dest])
        require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']) ==
                (rows[dest]['bytes'], rows[dest]['sha256']), f'Wrong AR1300 payload: {dest}')
        require(not rows[dest]['model'].endswith(RDO), f'AR1300 resource must keep accepted bytes: {dest}')
    dll = read(f'bg2hd/renderer/{RENDERER}')
    runtime = json.loads(read(f'{MOD}runtime-compatibility.json'))
    require(sha_bytes(dll) == digest == runtime['renderer']['ar1300_bridge']['renderer_sha256'] ==
            runtime['renderer']['map_water_runtime']['dll_sha256'] and
            runtime['owned_ini_keys'][OWNER][CONFIG['section']][CONFIG['key']] == CONFIG['value'],
            'AR1300 renderer or INI contract differs')
