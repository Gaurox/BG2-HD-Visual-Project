"""Project the exact Brynnlaw water assembly accepted on Steam dev."""

import json
from pathlib import Path
import re

from build_volume_candidate import COPY, MOD, RELEASE, ROOT, TP2, installed_sizes, json_bytes, require, sha_bytes
from project_ar0516_sphinct import version_order


SELECTION = 'manifests/ar1600-water-release-candidate.json'
SCOPE = 'required_ar1600_water_candidate'
RDO = '+PVRZ-RDO-T32'


def read_pinned(ref, *, tracked=False):
    path = ROOT / ref['path']
    data = path.read_bytes()
    if tracked:
        data = data.replace(b'\r\n', b'\n')
    require(sha_bytes(data) == ref['sha256'], f'AR1600 evidence differs: {path}')
    return json.loads(data)


def project_ar1600_water(base, build, metadata, removed, expected):
    release_name = f'{MOD}release.json'

    def read(name):
        return metadata[name] if name in metadata else base.read(name)

    selection = json.loads((RELEASE / SELECTION).read_bytes())
    if version_order(build['version']) <= version_order(selection['after_version']):
        return

    approval = read_pinned(selection['qa'], tracked=True)
    candidate = read_pinned(selection['candidate'])
    require(selection['selection'] == 'user-accepted' and approval['result'] == 'validated'
            and approval['selection'] == selection['candidate']
            and candidate['area'] == approval['area'] == selection['area'] == 'AR1600',
            'Missing Brynnlaw v2 user approval')
    inventory = candidate['files']
    source = (ROOT / selection['candidate']['path']).parent / 'override-candidate'
    component = selection['component_id']
    content_name = f'{MOD}content.json'
    layout_name = f'{MOD}payload-layout.json'
    optimization_name = f'{MOD}optimization-release.json'
    content = json.loads(read(content_name))
    layout = json.loads(read(layout_name))
    optimization = json.loads(read(optimization_name))
    rows = [row for row in content['entries'] if row['component_id'] == component]
    by_dest = {f'override/{name}': record for name, record in inventory.items()}
    require(len(rows) == len(by_dest) == selection['files']
            and {row['destination'] for row in rows} == by_dest.keys(), 'Incomplete AR1600 component')
    tp2 = read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    blocks = re.split(r'(?m)(?=^BEGIN )', tp2)
    position, = (i for i, block in enumerate(blocks) if re.search(rf'(?m)^  DESIGNATED {component}$', block))
    copies = COPY.findall(blocks[position])
    require(len(copies) == len(by_dest) and {dest for _, dest in copies} == by_dest.keys(), 'Incomplete AR1600 TP2')
    normalized_destinations = {name.lower() for name in by_dest}
    require(sum(dest.lower() in normalized_destinations for _, dest in COPY.findall(tp2)) == len(by_dest),
            'Duplicate AR1600 destination in TP2')
    members = {dest: member for member, dest in copies}
    obsolete = set()
    released_inputs = set()
    updated = 0
    base_pages = {f'A1600{page:02}.PVRZ' for page in range(selection['base_pages'])}

    for row in rows:
        dest = row['destination']
        name = Path(dest).name
        record = by_dest[dest]
        path = source / name
        data = path.read_bytes()
        digest = record['sha256']
        require(row['payload_group'] == selection['payload_group'] and dest == f'override/{name}'
                and (len(data), sha_bytes(data)) == (record['bytes'], digest), f'Invalid AR1600 asset: {dest}')
        member = members[dest]
        previous = sha_bytes(metadata[member]) if member in metadata else expected.get(member)
        previous_size = len(metadata[member]) if member in metadata else base.getinfo(member).file_size
        require((row['sha256'], row['bytes']) == (previous, previous_size), f'AR1600 copy differs from content: {dest}')
        if name in base_pages and row['model'].endswith(RDO):
            released_inputs.add(Path(row['source']).stem)
            row['model'] = row['model'].removesuffix(RDO)
            updated += 1
        if previous != digest:
            require(name in base_pages, f'Unexpected AR1600 renderer resource change: {dest}')
            replacement = f'bg2hd/payload/map-shared-pages/{digest}.PVRZ'
            metadata[replacement] = data
            obsolete.add(member)
            key = f'{component}/{dest}'
            require(layout['map_copy_sources'].get(key) == member, f'AR1600 copy layout differs: {dest}')
            layout['map_copy_sources'][key] = replacement
            blocks[position] = blocks[position].replace(f'~{member}~ ~{dest}~', f'~{replacement}~ ~{dest}~', 1)
        row.update(sha256=digest, bytes=len(data), source=path.relative_to(ROOT).as_posix(),
                   source_run=source.relative_to(ROOT).as_posix(), qa_status='validated')

    tp2 = ''.join(blocks)
    obsolete -= {member for member, _ in COPY.findall(tp2)}
    for member in obsolete:
        expected.pop(member, None)
        metadata.pop(member, None)
    removed.update(obsolete)

    still_optimized = {Path(row['source']).stem for row in content['entries'] if row['model'].endswith(RDO)}
    optimization['maps']['changed_destinations'] -= updated
    optimization['maps']['unique_inputs'] -= len(released_inputs - still_optimized)
    destinations, sizes = installed_sizes(content['entries'])
    installed = dict(destinations=destinations, by_kind=sizes, content_bytes=sum(sizes.values()))
    optimization['installed'].update(installed)
    build['installed_payload'].update(installed)

    release = json.loads(read(release_name))
    if SELECTION not in release['manifest_files']:
        release['manifest_files'].append(SELECTION)
    release['content_scope'][SCOPE] = SELECTION
    metadata.update({TP2: tp2.encode('utf-8'), release_name: json_bytes(release),
                     content_name: json_bytes(content), layout_name: json_bytes(layout),
                     optimization_name: json_bytes(optimization),
                     f'{MOD}{Path(SELECTION).name}': json_bytes(selection | {'inventory': inventory, 'user_qa': approval})})
    build['content_manifest_sha256'] = sha_bytes(metadata[content_name])
    build['archive_payload_files'] = sum(name.startswith('bg2hd/payload/')
                                        for name in (set(base.namelist()) - removed) | metadata.keys())


def verify_ar1600_archive(archive):
    release = json.loads(archive.read(f'{MOD}release.json'))
    if SCOPE not in release['content_scope']:
        return
    require(release['content_scope'][SCOPE] == SELECTION, 'Unexpected AR1600 release selection')
    selected = json.loads(archive.read(f'{MOD}{Path(SELECTION).name}'))
    content = json.loads(archive.read(f'{MOD}content.json'))
    layout = json.loads(archive.read(f'{MOD}payload-layout.json'))['map_copy_sources']
    records = selected['inventory']
    component = selected['component_id']
    rows = [row for row in content['entries'] if row['component_id'] == component]
    require(len(rows) == len(records) == selected['files']
            and {row['destination'] for row in rows} == {f'override/{name}' for name in records},
            'Wrong AR1600 archive inventory')
    script = archive.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    destinations = {row['destination'].lower() for row in rows}
    rules = [(dest, member) for member, dest in COPY.findall(script) if dest.lower() in destinations]
    copies = dict(rules)
    require(len(rules) == len(copies) == len(rows), 'AR1600 archive copy rules differ')
    for row in rows:
        dest = row['destination']
        name = Path(dest).name
        member = copies[dest]
        data = archive.read(member)
        record = records[name]
        require((len(data), sha_bytes(data)) == (record['bytes'], record['sha256']) == (row['bytes'], row['sha256']),
                f'Packaged bytes differ from validated AR1600: {dest}')
        if member.startswith('bg2hd/payload/map-shared-pages/'):
            require(layout.get(f'{component}/{dest}') == member, f'Packaged AR1600 layout differs: {dest}')

    map_opening = f'{MOD}map-opening-install.json'
    if map_opening in archive.NameToInfo:
        variant, = (row for row in json.loads(archive.read(map_opening))['variants'] if row['wed'] == 'AR1600')
        require(variant['wedHash'] == records['AR1600.WED']['sha256']
                and variant['hdHash'] == records['AR1600.TIS']['sha256']
                and {name + '.PVRZ' for name in variant['hdPages']}
                == {f'A1600{page:02}.PVRZ' for page in range(selected['base_pages'])},
                'Packaged AR1600 map opening binding differs')
